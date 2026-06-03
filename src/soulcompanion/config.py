"""Runtime configuration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment."""

    db_path: Path
    provider: str
    model_name: str
    openai_api_key: str | None
    base_url: str | None
    temperature: float
    session_id: str

    @staticmethod
    def from_env() -> "Settings":
        from soulcompanion.llm_gateway.config_store import load_llm_config

        saved = load_llm_config()
        db_path = Path(os.getenv("SOULCOMPANION_DB_PATH", "./data/soulcompanion.db"))
        provider = os.getenv("SOULCOMPANION_PROVIDER", saved.provider or "mock").strip().lower()
        default_model = "Qwen/Qwen2.5-14B-Instruct" if provider == "siliconflow" else "gpt-4o"
        model_name = os.getenv("SOULCOMPANION_MODEL_NAME", saved.model_name or default_model).strip()
        openai_api_key = os.getenv("SOULCOMPANION_OPENAI_API_KEY", saved.openai_api_key)
        base_url = os.getenv("SOULCOMPANION_BASE_URL", saved.base_url)
        temperature = float(os.getenv("SOULCOMPANION_TEMPERATURE", str(saved.temperature or 0.7)))
        session_id = os.getenv("SOULCOMPANION_SESSION_ID", "default-session")
        return Settings(
            db_path=db_path,
            provider=provider,
            model_name=model_name,
            openai_api_key=openai_api_key,
            base_url=base_url,
            temperature=temperature,
            session_id=session_id,
        )

    def to_llm_config(self):
        from soulcompanion.llm_gateway.config_store import LLMConfig

        return LLMConfig(
            provider=self.provider,
            model_name=self.model_name,
            base_url=self.base_url,
            openai_api_key=self.openai_api_key,
            temperature=self.temperature,
        )

