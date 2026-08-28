"""AI provider abstraction layer.

Supports two modes selected by settings.AI_PROVIDER:
  - "ollama": local Ollama (desktop mode, default)
  - "cloud":  cloud AI provider with OpenAI-compatible API (cloud mode)

The cloud provider uses the OpenAI chat completions API format, which is
compatible with many providers: OpenAI, Together AI, Groq, etc.
"""

import json
import logging
import time

import httpx
from typing import AsyncGenerator

from ..config import settings

logger = logging.getLogger(__name__)

FIRST_TOKEN_TIMEOUT = 180.0  # 3 minutes


class CloudAIService:
    """Service for communicating with cloud AI providers via OpenAI-compatible API."""

    def __init__(self):
        self.api_key = settings.CLOUD_AI_API_KEY
        self.base_url = settings.CLOUD_AI_BASE_URL.rstrip("/") if settings.CLOUD_AI_BASE_URL else ""
        self.model = settings.CLOUD_AI_MODEL
        self.vision_model = settings.CLOUD_AI_VISION_MODEL

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def is_available(self) -> bool:
        """Check if the cloud AI provider is reachable."""
        if not self.api_key or not self.base_url:
            return False
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{self.base_url}/models",
                    headers=self._headers(),
                )
                return resp.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[dict]:
        """Get available models from the cloud provider."""
        if not self.api_key or not self.base_url:
            return []
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{self.base_url}/models",
                    headers=self._headers(),
                )
                if resp.status_code == 200:
                    data = resp.json()
                    models = []
                    for m in data.get("data", []):
                        models.append({
                            "name": m.get("id", "unknown"),
                            "provider": "cloud",
                        })
                    return models
                return []
        except Exception:
            return []

    def resolve_model(self, requested_model: str, has_images: bool = False) -> str:
        """Resolve which cloud model to use."""
        if requested_model and requested_model != "auto":
            return requested_model
        if has_images:
            return self.vision_model
        return self.model

    async def chat_stream(
        self,
        messages: list[dict],
        model: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream a chat response from the cloud AI provider.

        Uses the OpenAI-compatible /chat/completions endpoint with streaming.
        Converts Ollama-style messages (with 'images') to OpenAI format.
        """
        use_model = model or self.model

        # Convert messages to OpenAI format
        openai_messages = []
        system_content = None

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            if role == "system":
                system_content = content
                continue

            # Handle image attachments (convert base64 to OpenAI vision format)
            images = msg.get("images", [])
            if images and role == "user":
                content_parts = [{"type": "text", "text": content}]
                for img_b64 in images:
                    content_parts.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{img_b64}",
                        },
                    })
                openai_messages.append({"role": role, "content": content_parts})
            else:
                openai_messages.append({"role": role, "content": content})

        # Add system message at the beginning
        if system_content:
            openai_messages.insert(0, {"role": "system", "content": system_content})

        payload = {
            "model": use_model,
            "messages": openai_messages,
            "stream": True,
        }

        logger.info(
            "[CLOUD AI] Streaming request: model=%s, messages=%d",
            use_model, len(openai_messages),
        )

        t_request = time.time()

        async with httpx.AsyncClient(timeout=httpx.Timeout(
            connect=30.0, read=FIRST_TOKEN_TIMEOUT, write=30.0, pool=10.0
        )) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=self._headers(),
            ) as response:
                t_connected = time.time() - t_request
                logger.info(
                    "[CLOUD AI] Connected in %.2fs, status=%d",
                    t_connected, response.status_code,
                )

                if response.status_code != 200:
                    error_body = await response.aread()
                    error_msg = error_body.decode()
                    logger.error(
                        "[CLOUD AI] Error %d: %s",
                        response.status_code, error_msg[:500],
                    )
                    raise RuntimeError(
                        f"Cloud AI returned {response.status_code}: {error_msg[:200]}"
                    )

                content_sent = False
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    # SSE format: "data: {...}"
                    if not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            content_sent = True
                            yield content
                    except json.JSONDecodeError:
                        continue

                t_done = time.time() - t_request
                logger.info(
                    "[CLOUD AI] Stream done after %.2fs, content_sent=%s",
                    t_done, content_sent,
                )

                if not content_sent:
                    yield "Sorry, the cloud AI model returned an empty response."


def get_ai_provider():
    """Factory function to get the appropriate AI provider.

    Returns CloudAIService when AI_PROVIDER=cloud.
    Returns OllamaService when AI_PROVIDER=ollama (or unset).
    """
    if settings.AI_PROVIDER == "cloud":
        return CloudAIService()
    # Default: Ollama (imported lazily to avoid circular imports)
    from .ollama_service import OllamaService
    return OllamaService()
