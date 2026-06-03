"""Recall hint selection for important memories."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import re

from soulcompanion.storage import SQLiteRepository


def _tokenize(text: str) -> set[str]:
    raw_tokens = [token for token in re.findall(r"[一-鿿A-Za-z0-9_]+", text.lower()) if token]
    tokens = set(raw_tokens)
    for token in raw_tokens:
        if len(token) >= 2:
            for start in range(0, len(token) - 1):
                tokens.add(token[start : start + 2])
    return tokens


@dataclass(frozen=True)
class RecallDecision:
    """Selected recall hint for the current turn."""

    memory_id: int
    hint: str
    score: float


class RecallService:
    """Rank important memories and produce a light recall hint."""

    def __init__(self, repository: SQLiteRepository) -> None:
        self._repository = repository

    def build_hint(self, session_id: str, user_text: str, closeness: float) -> RecallDecision | None:
        memories = self._repository.list_important_memories(session_id=session_id, limit=12)
        if not memories:
            return None

        query_tokens = _tokenize(user_text)
        best: RecallDecision | None = None
        now = datetime.now()
        recall_threshold = 2.0 if closeness < 0.45 else 1.4

        for memory in memories:
            memory_tokens = _tokenize(f"{memory['subject']} {memory['detail']}")
            overlap = len(query_tokens & memory_tokens)
            score = float(overlap * 2)
            if memory["emotion_tag"] in {"stress", "hurt", "tired", "happy", "excited"}:
                score += 0.6
            if memory["followup_at"]:
                due_time = datetime.strptime(memory["followup_at"], "%Y-%m-%d %H:%M:%S")
                if due_time <= now:
                    score += 1.1
            if memory["last_recalled_at"]:
                recalled_at = datetime.strptime(memory["last_recalled_at"], "%Y-%m-%d %H:%M:%S")
                if now - recalled_at < timedelta(hours=18):
                    score -= 1.6
            score -= 0.3 * int(memory["recall_count"])
            score += 0.5 * float(memory["importance_score"])
            if overlap == 0 and not self._is_due_and_meaningful(memory, now, closeness):
                continue
            if score < recall_threshold:
                continue
            hint = self._hint_for_memory(memory)
            candidate = RecallDecision(memory_id=int(memory["id"]), hint=hint, score=score)
            if best is None or candidate.score > best.score:
                best = candidate
        return best

    def _is_due_and_meaningful(self, memory: dict[str, object], now: datetime, closeness: float) -> bool:
        followup_at = memory.get("followup_at")
        if not followup_at:
            return False
        due_time = datetime.strptime(str(followup_at), "%Y-%m-%d %H:%M:%S")
        return due_time <= now and closeness >= 0.45

    def _hint_for_memory(self, memory: dict[str, object]) -> str:
        event_type = str(memory["event_type"])
        subject = str(memory["subject"])
        if event_type == "academic_event":
            return f"如果自然，可以轻轻提一句用户之前在意的“{subject}”，问问现在进展如何。不要生硬复述。"
        if event_type == "recurring_stressor":
            return f"如果合适，可以轻轻关联用户之前反复提到的压力源：{subject}。重点是接住情绪，不要追问太多。"
        if event_type == "social_event":
            return f"如果用户现在也显得低落，可以轻轻联系之前那件{subject}，语气柔一点。"
        if event_type == "positive_expectation":
            return f"如果现在气氛轻松，可以自然想起用户之前期待的事：{subject}。"
        if event_type == "stable_preference":
            return f"如果合适，可以自然提到用户偏好的事物：{subject}。不要刻意展示记忆。"
        return f"如果自然，可以联系用户之前提过的事：{subject}。"
