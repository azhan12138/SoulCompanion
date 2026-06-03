from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from soulcompanion.app_service import SoulCompanionService
from soulcompanion.config import Settings
from soulcompanion.llm_gateway.provider import ChatMessage, ChatProvider, MockProvider
from soulcompanion.orchestrator import ConversationOrchestrator
from soulcompanion.storage import SQLiteRepository
from soulcompanion.summary.daily import DailySummaryService


class StaticProvider(ChatProvider):
    def __init__(self) -> None:
        self.messages: list[ChatMessage] = []

    def complete(self, messages: list[ChatMessage], temperature: float) -> str:
        self.messages = messages
        return "你辛苦了，我会一直在。"


class OrchestratorTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self._tmp_dir.name) / "orchestrator.db"
        self.repo = SQLiteRepository(db_path)
        self.repo.init_schema()

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def test_handle_message_persists_turn_and_updates_state(self) -> None:
        provider = StaticProvider()
        orchestrator = ConversationOrchestrator(
            repository=self.repo,
            provider=provider,
            model_name="mock",
            temperature=0.7,
        )
        output = orchestrator.handle_message("s1", "今天有点焦虑")
        self.assertIn("一直在", output.assistant_text)
        turns = self.repo.list_recent_turns("s1", limit=3)
        self.assertEqual(len(turns), 1)
        self.assertEqual(turns[0]["user_message"], "今天有点焦虑")
        profile = self.repo.list_profile_items("s1", limit=5)
        self.assertEqual(profile, [])
        prompt_text = "\n".join(message.content for message in provider.messages)
        self.assertIn("小型陪伴角色", prompt_text)
        self.assertIn("关系阶段", prompt_text)
        self.assertIn("桌宠可见状态", prompt_text)
        self.assertIn("回忆提示", prompt_text)
        self.assertIn("当前对话优先策略", prompt_text)

    def test_orchestrator_marks_important_memories(self) -> None:
        provider = StaticProvider()
        orchestrator = ConversationOrchestrator(
            repository=self.repo,
            provider=provider,
            model_name="mock",
            temperature=0.7,
        )
        output = orchestrator.handle_message("s1", "我明天要考试，真的有点焦虑")
        self.assertTrue(output.important_memory_ids)
        memories = self.repo.list_important_memories("s1", limit=5)
        self.assertEqual(memories[0]["event_type"], "academic_event")

    def test_comfort_first_mode_is_in_prompt(self) -> None:
        provider = StaticProvider()
        orchestrator = ConversationOrchestrator(
            repository=self.repo,
            provider=provider,
            model_name="mock",
            temperature=0.7,
        )
        output = orchestrator.handle_message("s1", "我今天考试考砸了，真的很难过")
        self.assertEqual(output.conversation_mode, "comfort_first")
        prompt_text = "\n".join(message.content for message in provider.messages)
        self.assertIn("当前对话优先策略: comfort_first", prompt_text)

    def test_mock_provider_does_not_echo_internal_prompt_context(self) -> None:
        provider = MockProvider()
        prompt = """
风格标签: neutral_warm
关系阶段: 初识期
桌宠可见状态: 开心摇尾巴
用户画像摘要: name=小林；nickname=林林；likes=乌龙茶
回忆提示:
如果自然，可以提到用户之前在意的考试。

当前用户输入:
今天有点累
"""
        response = provider.complete([ChatMessage(role="user", content=prompt)], temperature=0.7)
        self.assertNotIn("风格标签", response)
        self.assertNotIn("用户画像摘要", response)
        self.assertNotIn("关系阶段", response)
        self.assertIn("我在呢", response)

    def test_daily_summary_service_generates_summary(self) -> None:
        self.repo.save_turn(
            session_id="s1",
            user_message="今天有点累",
            assistant_message="辛苦啦",
            memory_context="",
            emotion_snapshot={"closeness": 0.2, "mood": 0.4, "energy": 0.5},
            model_name="mock",
            temperature=0.7,
        )
        summary = DailySummaryService(self.repo, provider=StaticProvider()).refresh_for_date("s1", date.today())
        self.assertIsNotNone(summary)

    def test_daily_summary_avoids_stale_name_and_likes(self) -> None:
        self.repo.upsert_profile_item("s1", "name", "小林", 0.9)
        self.repo.upsert_profile_item("s1", "likes", "乌龙茶", 0.9)
        self.repo.save_turn(
            session_id="s1",
            user_message="今天考试没考好，有点难过",
            assistant_message="这一下真的很难受。",
            memory_context="",
            emotion_snapshot={"closeness": 0.3, "mood": 0.3, "energy": 0.4},
            model_name="mock",
            temperature=0.7,
        )
        summary = DailySummaryService(self.repo, provider=StaticProvider()).refresh_for_date("s1", date.today())
        self.assertIsNotNone(summary)
        assert summary is not None
        overview_text = str(summary.overview)
        self.assertNotIn("小林", overview_text)
        self.assertNotIn("乌龙茶", overview_text)

    def test_service_suppresses_same_turn_proactive_for_negative_input(self) -> None:
        settings = Settings(
            db_path=Path(self._tmp_dir.name) / "service.db",
            provider="mock",
            model_name="mock",
            openai_api_key=None,
            base_url=None,
            temperature=0.7,
            session_id="s1",
        )
        service = SoulCompanionService(settings)
        reply = service.handle_user_text("我今天考试考砸了，真的很难过")
        self.assertNotIn("我过来打个小招呼", reply)


if __name__ == "__main__":
    unittest.main()
