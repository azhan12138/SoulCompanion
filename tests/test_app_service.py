from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from soulcompanion.app_service import SoulCompanionService
from soulcompanion.config import Settings


class AppServiceConversationTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.settings = Settings(
            db_path=Path(self._tmp_dir.name) / "service.db",
            provider="mock",
            model_name="mock",
            openai_api_key=None,
            base_url=None,
            temperature=0.7,
            session_id="s1",
        )
        self.service = SoulCompanionService(self.settings)

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def test_start_new_conversation_switches_session_and_keeps_old_turns_isolated(self) -> None:
        first_reply = self.service.handle_user_text("今天有点累")
        self.assertTrue(first_reply)
        old_session_id = self.service._settings.session_id
        old_turns = self.service._repository.list_recent_turns(old_session_id, limit=5)
        self.assertEqual(len(old_turns), 1)

        message = self.service.start_new_conversation()

        self.assertIn("新的小纸页", message)
        self.assertNotEqual(old_session_id, self.service._settings.session_id)
        new_turns = self.service._repository.list_recent_turns(self.service._settings.session_id, limit=5)
        self.assertEqual(new_turns, [])
        still_old_turns = self.service._repository.list_recent_turns(old_session_id, limit=5)
        self.assertEqual(len(still_old_turns), 1)

    def test_start_new_conversation_resets_emotion_state_for_new_session(self) -> None:
        self.service._repository.save_emotion_state(
            session_id=self.service._settings.session_id,
            state={"closeness": 0.9, "mood": 0.2, "energy": 0.1},
        )

        self.service.start_new_conversation()

        new_state = self.service._repository.load_emotion_state(self.service._settings.session_id)
        self.assertEqual(new_state, {"closeness": 0.2, "mood": 0.5, "energy": 0.8})


if __name__ == "__main__":
    unittest.main()
