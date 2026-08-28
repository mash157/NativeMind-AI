from typing import AsyncGenerator

from ..config import settings
from .ai_provider import get_ai_provider, CloudAIService
from .ollama_service import OllamaService


class ChatService:
    """High-level chat service that wraps the configured AI provider.

    Supports both Ollama (local/desktop) and cloud AI providers.
    Provider is selected by settings.AI_PROVIDER.
    """

    def __init__(self):
        self.provider = get_ai_provider()
        self._is_cloud = isinstance(self.provider, CloudAIService)

    @property
    def is_cloud(self) -> bool:
        return self._is_cloud

    async def is_available(self) -> bool:
        """Check if the AI provider is reachable."""
        return await self.provider.is_available()

    async def list_models(self) -> list[dict]:
        """List available models from the provider."""
        return await self.provider.list_models()

    async def stream_chat(
        self,
        messages: list[dict],
        model: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream a chat completion from the configured AI provider."""
        async for chunk in self.provider.chat_stream(messages, model):
            yield chunk
