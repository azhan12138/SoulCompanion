from __future__ import annotations

import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from soulcompanion.config import Settings
from soulcompanion.llm_gateway.config_store import LLMConfig, load_llm_config, save_llm_config
from soulcompanion.llm_gateway.presets import get_provider_preset


class LLMConfigStoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.config_path = Path(self._tmp_dir.name) / "llm_config.json"

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def test_save_and_load_llm_config(self) -> None:
        save_llm_config(
            LLMConfig(
                provider="deepseek",
                model_name="deepseek-chat",
                base_url="https://api.deepseek.com",
                openai_api_key="secret",
                temperature=0.3,
            ),
            self.config_path,
        )
        loaded = load_llm_config(self.config_path)
        self.assertEqual(loaded.provider, "deepseek")
        self.assertEqual(loaded.model_name, "deepseek-chat")
        self.assertEqual(loaded.openai_api_key, "secret")
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(self.config_path.stat().st_mode), 0o600)
        else:
            self.assertTrue(self.config_path.exists())

    def test_settings_load_saved_config_and_env_overrides(self) -> None:
        save_llm_config(
            LLMConfig(
                provider="deepseek",
                model_name="deepseek-chat",
                base_url="https://api.deepseek.com",
                openai_api_key="saved-key",
                temperature=0.3,
            ),
            self.config_path,
        )
        env = {
            "SOULCOMPANION_CONFIG_PATH": str(self.config_path),
            "SOULCOMPANION_PROVIDER": "mock",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = Settings.from_env()
        self.assertEqual(settings.provider, "mock")
        self.assertEqual(settings.model_name, "deepseek-chat")
        self.assertEqual(settings.openai_api_key, "saved-key")

    def test_provider_presets_include_required_entries(self) -> None:
        self.assertFalse(get_provider_preset("mock").requires_api_key)
        self.assertEqual(get_provider_preset("deepseek").base_url, "https://api.deepseek.com")
        self.assertEqual(get_provider_preset("siliconflow").base_url, "https://api.siliconflow.cn/v1")


if __name__ == "__main__":
    unittest.main()
