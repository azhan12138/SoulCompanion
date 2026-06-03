from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from soulcompanion.proactive_module import ProactiveService, RuntimeSignals
from soulcompanion.storage import SQLiteRepository


class ProactiveServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self._tmp_dir.name) / "proactive.db"
        self.repo = SQLiteRepository(db_path)
        self.repo.init_schema()

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def test_generates_message_on_trigger(self) -> None:
        self.repo.save_important_memory(
            session_id="s1",
            event_type="academic_event",
            subject="课程汇报",
            detail="明天汇报",
            emotion_tag="stress",
            importance_score=0.9,
            status="upcoming",
            followup_at=datetime.now(),
            source_turn_id=1,
        )
        service = ProactiveService(self.repo, cooldown_minutes=0, daily_limit=10)
        message = service.maybe_generate(
            "s1",
            RuntimeSignals(
                hour=2,
                cpu_load=0.95,
                closeness=0.7,
                mood=0.42,
                energy=0.5,
                recent_negative_turns=2,
                turns_today=1,
                due_event_count=1,
            ),
        )
        self.assertIsNotNone(message)
        count = self.repo.count_proactive_events_since(
            datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        )
        self.assertEqual(count, 1)

    def test_generates_message_on_emotional_checkin(self) -> None:
        service = ProactiveService(self.repo, cooldown_minutes=0, daily_limit=10)
        message = service.maybe_generate(
            "s1",
            RuntimeSignals(
                hour=21,
                cpu_load=0.4,
                closeness=0.6,
                mood=0.32,
                energy=0.4,
                recent_negative_turns=3,
                turns_today=2,
                due_event_count=0,
            ),
        )
        self.assertIsNotNone(message)
        self.assertIn("有点累", message)

    def test_respects_daily_limit(self) -> None:
        service = ProactiveService(self.repo, cooldown_minutes=0, daily_limit=1)
        first = service.maybe_generate(
            "s1",
            RuntimeSignals(2, 0.95, 0.7, 0.4, 0.5, 2, 1, 0),
        )
        second = service.maybe_generate(
            "s1",
            RuntimeSignals(2, 0.95, 0.7, 0.4, 0.5, 2, 1, 0),
        )
        self.assertIsNotNone(first)
        self.assertIsNone(second)


if __name__ == "__main__":
    unittest.main()
