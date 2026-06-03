"""Daily companion summary generation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from soulcompanion.llm_gateway import ChatMessage, ChatProvider
from soulcompanion.storage import SQLiteRepository


@dataclass(frozen=True)
class DailySummaryResult:
    """Generated daily summary payload."""

    summary_date: date
    overview: dict[str, Any]
    summary_text: str
    mood_trend: str
    followup_items: list[str]


class DailySummaryService:
    """Aggregate one day's interaction into a companion summary."""

    def __init__(self, repository: SQLiteRepository, provider: ChatProvider | None = None) -> None:
        self._repository = repository
        self._provider = provider

    def refresh_for_date(self, session_id: str, summary_date: date) -> DailySummaryResult | None:
        turns = self._repository.list_turns_for_date(session_id=session_id, summary_date=summary_date)
        if not turns:
            return None

        important_memories = self._repository.list_important_memories(session_id=session_id, limit=12)
        daily_events = [
            memory
            for memory in important_memories
            if str(memory["created_at"]).startswith(summary_date.isoformat())
            or str(memory["updated_at"]).startswith(summary_date.isoformat())
        ]
        proactive_events = self._repository.list_proactive_events_for_date(summary_date)
        daily_profile_items = self._repository.list_profile_items_for_date(session_id=session_id, target_date=summary_date, limit=6)

        mood_trend = self._build_mood_trend(turns)
        followup_items = self._build_followups(daily_events)
        overview = {
            "turn_count": len(turns),
            "mood_trend": mood_trend,
            "key_topics": [event["subject"] for event in daily_events[:4]],
            "today_profile_updates": [
                f"{item['profile_key']}={item['profile_value']}"
                for item in daily_profile_items
                if item["profile_key"] not in {"name", "nickname", "likes"}
            ][:3],
            "proactive_count": sum(1 for event in proactive_events if event["sent"]),
            "user_messages": [turn["user_message"] for turn in turns[-4:]],
        }
        summary_text = self._render_summary_text(overview=overview, followup_items=followup_items)
        self._repository.save_daily_summary(
            session_id=session_id,
            summary_date=summary_date,
            overview=overview,
            summary_text=summary_text,
            mood_trend=mood_trend,
            followup_items=followup_items,
        )
        return DailySummaryResult(
            summary_date=summary_date,
            overview=overview,
            summary_text=summary_text,
            mood_trend=mood_trend,
            followup_items=followup_items,
        )

    def _build_mood_trend(self, turns: list[dict[str, Any]]) -> str:
        mood_values = [float(turn["emotion_snapshot"]["mood"]) for turn in turns if turn.get("emotion_snapshot")]
        if not mood_values:
            return "整体平稳"
        first = mood_values[0]
        last = mood_values[-1]
        if min(mood_values) < 0.38 and last > first + 0.08:
            return "先低后回暖"
        if max(mood_values) > 0.7 and last < first - 0.08:
            return "先开心后疲惫"
        if last - first > 0.08:
            return "逐渐放松起来"
        if first - last > 0.08:
            return "后半段有点低落"
        return "整体平稳"

    def _build_followups(self, daily_events: list[dict[str, Any]]) -> list[str]:
        items: list[str] = []
        for event in daily_events:
            if event["status"] in {"upcoming", "ongoing", "open", "celebration"}:
                items.append(str(event["subject"]))
        return items[:4]

    def _render_summary_text(self, overview: dict[str, Any], followup_items: list[str]) -> str:
        if self._provider is not None:
            prompt = (
                "请把下面这份 SoulCompanion 的日总结概览，写成 2-3 句温柔自然、像桌宠在收尾时会说的话。"
                "不要写成报告，不要列点，直接说人话。"
                "只能根据今天的对话、今天的重要事件、今天的情绪趋势来写。"
                "不要调用今天之前的昵称、名字、喜好，也不要凭空称呼用户。\n"
                f"概览: {overview}\n"
                f"后续关注: {followup_items}"
            )
            try:
                text = self._provider.complete([ChatMessage(role="user", content=prompt)], temperature=0.5).strip()
                if text:
                    return text
            except Exception:
                pass

        topic_text = "、".join(overview.get("key_topics", [])[:3]) or "一些日常小事"
        followup_text = "、".join(followup_items[:2]) if followup_items else "先轻轻陪着你"
        return (
            f"今天我们聊了 {overview.get('turn_count', 0)} 轮，整体感觉是“{overview.get('mood_trend', '整体平稳')}”。"
            f"我记住了 {topic_text}，接下来会留心 {followup_text}。"
        )
