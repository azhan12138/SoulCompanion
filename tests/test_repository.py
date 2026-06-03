from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from soulcompanion.storage import SQLiteRepository


class SQLiteRepositoryTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self._tmp_dir.name) / "test.db"
        self.repo = SQLiteRepository(db_path)
        self.repo.init_schema()

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def test_save_and_load_emotion_state(self) -> None:
        state = {"closeness": 0.8, "mood": 0.6, "energy": 0.4}
        self.repo.save_emotion_state("s1", state)
        loaded = self.repo.load_emotion_state("s1")
        self.assertEqual(state, loaded)

    def test_save_turn_and_list_recent(self) -> None:
        self.repo.save_turn(
            session_id="s1",
            user_message="今天有点累",
            assistant_message="辛苦啦，先喝点水。",
            memory_context="",
            emotion_snapshot={"closeness": 0.2, "mood": 0.5, "energy": 0.7},
            model_name="mock",
            temperature=0.7,
            token_usage=None,
        )
        turns = self.repo.list_recent_turns(session_id="s1", limit=5)
        self.assertEqual(len(turns), 1)
        self.assertEqual(turns[0]["user_message"], "今天有点累")
        self.assertEqual(turns[0]["assistant_message"], "辛苦啦，先喝点水。")
        self.assertIn("id", turns[0])

    def test_save_and_recall_important_memory(self) -> None:
        memory_id = self.repo.save_important_memory(
            session_id="s1",
            event_type="academic_event",
            subject="课程汇报",
            detail="我明天要做课程汇报，好焦虑",
            emotion_tag="stress",
            importance_score=0.9,
            status="upcoming",
            followup_at=datetime.now(),
            source_turn_id=1,
        )
        memories = self.repo.list_important_memories("s1", limit=5)
        self.assertEqual(memories[0]["id"], memory_id)
        self.repo.mark_important_memory_recalled(memory_id)
        recalled = self.repo.list_important_memories("s1", limit=5)[0]
        self.assertEqual(recalled["recall_count"], 1)

    def test_save_and_load_daily_summary(self) -> None:
        self.repo.save_daily_summary(
            session_id="s1",
            summary_date=date.today(),
            overview={"turn_count": 2},
            summary_text="今天聊了两轮。",
            mood_trend="整体平稳",
            followup_items=["课程汇报"],
        )
        summary = self.repo.load_daily_summary("s1", date.today())
        self.assertIsNotNone(summary)
        assert summary is not None
        self.assertEqual(summary["summary_text"], "今天聊了两轮。")
        self.assertEqual(summary["followup_items"], ["课程汇报"])


if __name__ == "__main__":
    unittest.main()
