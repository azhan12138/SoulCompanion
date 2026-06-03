"""Local LLM configuration persistence."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class LLMConfig:
    provider: str | None = None
    model_name: str | None = None
    base_url: str | None = None
    openai_api_key: str | None = None
    temperature: float | None = None

    @staticmethod
    def from_dict(raw: dict[str, Any]) -> "LLMConfig":
        temperature = raw.get("temperature")
        return LLMConfig(
            provider=_clean(raw.get("provider")),
            model_name=_clean(raw.get("model_name")),
            base_url=_clean(raw.get("base_url")),
            openai_api_key=_clean(raw.get("openai_api_key")),
            temperature=float(temperature) if temperature not in (None, "") else None,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model_name": self.model_name,
            "base_url": self.base_url,
            "openai_api_key": self.openai_api_key,
            "temperature": self.temperature,
        }


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def get_config_path() -> Path:
    configured = os.getenv("SOULCOMPANION_CONFIG_PATH")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".config" / "soulcompanion" / "llm_config.json"


def load_llm_config(path: Path | None = None) -> LLMConfig:
    config_path = path or get_config_path()
    if not config_path.exists():
        return LLMConfig()
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return LLMConfig()
    if not isinstance(raw, dict):
        return LLMConfig()
    return LLMConfig.from_dict(raw)


def save_llm_config(config: LLMConfig, path: Path | None = None) -> Path:
    config_path = path or get_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(config.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        config_path.chmod(0o600)
    except OSError:
        pass
    return config_path
