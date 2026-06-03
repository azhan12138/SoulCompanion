from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from soulcompanion.app_service import SoulCompanionService
from soulcompanion.config import Settings
from soulcompanion.summary.daily import DailySummaryResult
from soulcompanion.summary.exporter import DailySummaryExporter


class DailySummaryExportTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._base_path = Path(self._tmp_dir.name)

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def test_exporter_writes_markdown_log(self) -> None:
        exporter = DailySummaryExporter(self._base_path / "logs")
        result = DailySummaryResult(
            summary_date=date(2026, 6, 1),
            overview={"turn_count": 3, "key_topics": ["考试", "课程汇报"]},
            summary_text="今天有一点辛苦，但还是慢慢稳下来了。",
            mood_trend="先低后回暖",
            followup_items=["考试", "课程汇报"],
        )

        export_path = exporter.export(result)

        self.assertEqual(export_path.name, "2026-06-01.md")
        content = export_path.read_text(encoding="utf-8")
        self.assertIn("# SoulCompanion Daily Log - 2026-06-01", content)
        self.assertIn("今天有一点辛苦", content)
        self.assertIn("- 对话轮数：3", content)
        self.assertIn("- 情绪趋势：先低后回暖", content)
        self.assertIn("- 考试", content)

    def test_service_exports_latest_daily_summary(self) -> None:
        settings = Settings(
            db_path=self._base_path / "service.db",
            provider="mock",
            model_name="mock",
            openai_api_key=None,
            base_url=None,
            temperature=0.7,
            session_id="s1",
        )
        service = SoulCompanionService(settings)
        service._daily_summary_exporter = DailySummaryExporter(self._base_path / "daily_logs")
        service._repository.save_turn(
            session_id="s1",
            user_message="今天考试结束了，有点失落",
            assistant_message="这一下确实挺难受的。",
            memory_context="",
            emotion_snapshot={"closeness": 0.3, "mood": 0.35, "energy": 0.4},
            model_name="mock",
            temperature=0.7,
        )

        export_path = service.export_daily_summary(date.today())

        self.assertIsNotNone(export_path)
        assert export_path is not None
        self.assertTrue(export_path.exists())
        content = export_path.read_text(encoding="utf-8")
        self.assertIn(str(date.today()), content)
        self.assertIn("情绪趋势", content)

    def test_service_returns_none_when_no_summary_to_export(self) -> None:
        settings = Settings(
            db_path=self._base_path / "empty.db",
            provider="mock",
            model_name="mock",
            openai_api_key=None,
            base_url=None,
            temperature=0.7,
            session_id="s1",
        )
        service = SoulCompanionService(settings)
        service._daily_summary_exporter = DailySummaryExporter(self._base_path / "daily_logs")

        export_path = service.export_daily_summary(date.today())

        self.assertIsNone(export_path)


if __name__ == "__main__":
    unittest.main()
