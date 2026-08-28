import json
import logging
import time

import httpx
from typing import AsyncGenerator

from ..config import settings

logger = logging.getLogger(__name__)

# Safety: maximum time to wait for first token from Ollama before aborting
FIRST_TOKEN_TIMEOUT = 180.0  # 3 minutes


class OllamaService:
    """Service for communicating with the local Ollama API."""

    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL

    async def is_available(self) -> bool:
        """Check if Ollama is running and reachable."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[dict]:
        """Get installed models from Ollama."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                if resp.status_code == 200:
                    data = resp.json()
                    models = []
                    for m in data.get("models", []):
                        models.append({
                            "name": m.get("name", "unknown"),
                            "provider": "ollama",
                        })
                    return models
                return []
        except Exception:
            return []

    async def chat_stream(
        self,
        messages: list[dict],
        model: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream a chat response from Ollama, yielding content chunks.

        Messages can contain an optional 'images' key with base64-encoded image data.
        Handles Qwen3 thinking mode by filtering out internal reasoning.
        """
        use_model = model or self.model
        num_ctx = settings.OLLAMA_NUM_CTX

        payload = {
            "model": use_model,
            "messages": messages,
            "stream": True,
            "options": {
                "num_ctx": num_ctx,
            },
        }

        # Only set think=false for thinking models (qwen3:8b, deepseek-r1)
        if "vl" not in use_model and "deepseek" not in use_model:
            payload["think"] = False

        # ── Debug logging ──
        total_chars = sum(len(m.get("content", "")) for m in messages)
        total_images = sum(len(m.get("images", [])) for m in messages)
        logger.info(
            "[OLLAMA DEBUG] Sending request: model=%s, num_ctx=%d, messages=%d, "
            "approx_chars=%d, approx_tokens=~%d, images=%d",
            use_model, num_ctx, len(messages),
            total_chars, total_chars // 4, total_images,
        )

        # Log each message summary
        for i, msg in enumerate(messages):
            role = msg.get("role", "?")
            content_len = len(msg.get("content", ""))
            image_count = len(msg.get("images", []))
            preview = msg.get("content", "")[:100].replace("\n", " ")
            logger.info(
                "[OLLAMA DEBUG] msg[%d] role=%s len=%d images=%d preview='%s...'",
                i, role, content_len, image_count, preview,
            )

        t_request = time.time()
        logger.info("[OLLAMA DEBUG] HTTP POST to %s/api/chat ...", self.base_url)

        async with httpx.AsyncClient(timeout=httpx.Timeout(
            connect=30.0, read=FIRST_TOKEN_TIMEOUT, write=30.0, pool=10.0
        )) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=payload,
            ) as response:
                t_connected = time.time() - t_request
                logger.info("[OLLAMA DEBUG] HTTP connected in %.2fs, status=%d", t_connected, response.status_code)

                if response.status_code != 200:
                    error_body = await response.aread()
                    error_msg = error_body.decode()
                    logger.error(
                        "[OLLAMA DEBUG] Error %d from %s: %s",
                        response.status_code, use_model, error_msg[:500],
                    )
                    # Parse the error for context overflow specifically
                    if "exceed_context_size_error" in error_msg:
                        raise RuntimeError(
                            f"The document is too large for {use_model}'s context window "
                            f"(configured: {num_ctx} tokens). "
                            f"Try asking about a specific section or page."
                        )
                    raise RuntimeError(
                        f"Ollama returned {response.status_code}: {error_msg[:200]}"
                    )

                logger.info("[OLLAMA DEBUG] Stream opened, waiting for chunks...")
                in_thinking = False
                sent_model = False
                content_sent = False
                chunk_count = 0

                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    message = chunk.get("message", {})
                    content = message.get("content", "")
                    done = chunk.get("done", False)

                    if done:
                        t_done = time.time() - t_request
                        logger.info("[OLLAMA DEBUG] Stream done after %.2fs (%d chunks, content_sent=%s)",
                                    t_done, chunk_count, content_sent)
                        return

                    chunk_count += 1

                    # Log first content chunk for debugging
                    if content and not sent_model:
                        sent_model = True
                        t_first = time.time() - t_request
                        logger.info(
                            "[OLLAMA DEBUG] First content chunk in %.2fs, model=%s, chunk_len=%d",
                            t_first, use_model, len(content),
                        )

                    # ── Handle Qwen3 thinking mode ──
                    if "<think>" in content:
                        before = content.split("<think>")[0]
                        in_thinking = True
                        remainder = content.split("<think>", 1)[1]
                        if "</think>" in remainder:
                            after = remainder.split("</think>", 1)[1]
                            content = before + after
                            in_thinking = False
                        else:
                            content = before
                    elif in_thinking:
                        if "</think>" in content:
                            content = content.split("</think>", 1)[1]
                            in_thinking = False
                        else:
                            content = ""

                    if content:
                        content_sent = True
                        yield content

                # If stream ended without any content, yield an error message
                if not content_sent:
                    logger.warning("[OLLAMA DEBUG] Stream completed with NO content for model=%s", use_model)
                    yield f"Sorry, the model ({use_model}) returned an empty response. This can happen if the request was too large for the model's context window."
