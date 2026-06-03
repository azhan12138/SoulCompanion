from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from soulcompanion.memory_alaya.compression import query_aware_compress
from soulcompanion.memory_alaya.important_events import ImportantMemoryService
from soulcompanion.memory_alaya.profile import ProfileExtractor
from soulcompanion.memory_alaya.recall import RecallService
from soulcompanion.storage import SQLiteRepository


class MemoryAndProfileTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self._tmp_dir.name) / "memory.db"
        self.repo = SQLiteRepository(db_path)
        self.repo.init_schema()

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def test_query_aware_compress_prefers_relevant_memory(self) -> None:
        query = "今天加班很累"
        memories = [
            "用户: 我喜欢抹茶蛋糕",
            "用户: 最近加班到凌晨两点，感觉很累",
            "用户: 想周末去散步放松",
        ]
        compressed = query_aware_compress(query=query, memory_texts=memories, max_chars=100)
        self.assertIn("加班", compressed)
        self.assertIn("累", compressed)

    def test_profile_extractor_updates_profile(self) -> None:
        extractor = ProfileExtractor(self.repo)
        extractor.update_from_user_text(
            "s1",
            "我叫小林，可以叫我林林，我是一名设计师，我喜欢乌龙茶，而且我经常熬夜",
        )
        summary = extractor.build_summary("s1")
        self.assertIn("name=小林", summary)
        self.assertIn("nickname=林林", summary)
        self.assertIn("identity=设计师", summary)
        self.assertIn("likes=乌龙茶", summary)

    def test_important_memory_service_extracts_event(self) -> None:
        service = ImportantMemoryService(self.repo)
        memory_ids = service.extract_and_store("s1", "我明天要做课程汇报，最近真的好焦虑")
        self.assertTrue(memory_ids)
        memories = self.repo.list_important_memories("s1", limit=5)
        self.assertEqual(memories[0]["event_type"], "academic_event")

    def test_recall_service_returns_hint(self) -> None:
        important = ImportantMemoryService(self.repo)
        important.extract_and_store("s1", "我明天要考试，真的很焦虑")
        recall = RecallService(self.repo).build_hint("s1", "我还是很担心明天那场考试", closeness=0.7)
        self.assertIsNotNone(recall)
        assert recall is not None
        self.assertIn("考试", recall.hint)


if __name__ == "__main__":
    unittest.main()
