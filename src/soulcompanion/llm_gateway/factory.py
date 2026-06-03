"""LLM provider factory."""

from __future__ import annotations

from soulcompanion.config import Settings
from soulcompanion.errors import ConfigurationError
from soulcompanion.llm_gateway.provider import ChatProvider, MockProvider, OpenAICompatibleProvider


def build_provider(settings: Settings) -> ChatProvider:
    """Build provider from runtime settings."""
    if settings.provider == "mock":
        return MockProvider()

    # Treat OpenAI-compatible providers (OpenAI, DeepSeek, Qwen, SiliconFlow, etc.)
    openai_like = {"openai", "deepseek", "qwen", "siliconflow", "qwen3", "qwen3.5", "qwen3.5-4b"}
    if settings.provider in openai_like or settings.base_url:
        if not settings.openai_api_key:
            raise ConfigurationError(
                "SOULCOMPANION_OPENAI_API_KEY is required for OpenAI-compatible providers."
            )
        return OpenAICompatibleProvider(
            api_key=settings.openai_api_key,
            model_name=settings.model_name,
            base_url=settings.base_url,
        )

    raise ConfigurationError(
        f"Unsupported provider '{settings.provider}'. Use one of: mock, openai, deepseek or set SOULCOMPANION_BASE_URL for OpenAI-compatible hosts."
    )

