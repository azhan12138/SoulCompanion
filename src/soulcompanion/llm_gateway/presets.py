"""LLM provider presets."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderPreset:
    provider: str
    label: str
    base_url: str | None
    models: tuple[str, ...]
    requires_api_key: bool


PROVIDER_PRESETS: tuple[ProviderPreset, ...] = (
    ProviderPreset("mock", "Mock（本地测试）", None, ("mock",), False),
    ProviderPreset("openai", "OpenAI", None, ("gpt-4o", "gpt-4.1-mini", "gpt-4o-mini"), True),
    ProviderPreset("deepseek", "DeepSeek", "https://api.deepseek.com", ("deepseek-chat", "deepseek-reasoner"), True),
    ProviderPreset(
        "siliconflow",
        "SiliconFlow",
        "https://api.siliconflow.cn/v1",
        ("Qwen/Qwen2.5-14B-Instruct", "Qwen/Qwen2.5-7B-Instruct", "deepseek-ai/DeepSeek-V3"),
        True,
    ),
)


def get_provider_preset(provider: str) -> ProviderPreset | None:
    normalized = provider.strip().lower()
    for preset in PROVIDER_PRESETS:
        if preset.provider == normalized:
            return preset
    return None
