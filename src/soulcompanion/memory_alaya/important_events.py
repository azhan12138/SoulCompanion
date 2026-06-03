"""Important event extraction and structured memory."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import re

from soulcompanion.storage import SQLiteRepository


NEGATIVE_EVENT_TOKENS = ("焦虑", "压力", "崩", "累", "烦", "难受", "失眠")
POSITIVE_EVENT_TOKENS = ("开心", "顺利", "通过", "完成", "期待", "喜欢")


@dataclass(frozen=True)
class ImportantMemoryCandidate:
    """Structured important event candidate."""

    event_type: str
    subject: str
    detail: str
    emotion_tag: str
    importance_score: float
    status: str
    followup_at: datetime | None


class ImportantMemoryService:
    """Extract and store high-value life events from user text."""

    def __init__(self, repository: SQLiteRepository) -> None:
        self._repository = repository

    def extract_and_store(self, session_id: str, user_text: str, source_turn_id: int | None = None) -> list[int]:
        memory_ids: list[int] = []
        for candidate in self.extract_candidates(user_text):
            memory_id = self._repository.save_important_memory(
                session_id=session_id,
                event_type=candidate.event_type,
                subject=candidate.subject,
                detail=candidate.detail,
                emotion_tag=candidate.emotion_tag,
                importance_score=candidate.importance_score,
                status=candidate.status,
                followup_at=candidate.followup_at,
                source_turn_id=source_turn_id,
            )
            memory_ids.append(memory_id)
        return memory_ids

    def extract_candidates(self, user_text: str) -> list[ImportantMemoryCandidate]:
        text = user_text.strip()
        if not text:
            return []

        candidates: list[ImportantMemoryCandidate] = []
        lowered = text.lower()

        academic_match = re.search(r"(考试|考核|答辩|汇报|作业|ddl|论文|项目)", lowered, re.I)
        if academic_match:
            subject = self._subject_from_text(text, academic_match.group(1))
            candidates.append(
                ImportantMemoryCandidate(
                    event_type="academic_event",
                    subject=subject,
                    detail=text,
                    emotion_tag=self._emotion_for_text(text),
                    importance_score=self._importance_for_text(text, base=0.78),
                    status="upcoming" if self._mentions_future(text) else "ongoing",
                    followup_at=self._followup_time(text, preferred_hours=18),
                )
            )

        if any(token in text for token in ("失眠", "睡不着", "熬夜", "凌晨")):
            candidates.append(
                ImportantMemoryCandidate(
                    event_type="sleep_pattern",
                    subject="最近睡眠状态不太好",
                    detail=text,
                    emotion_tag="tired",
                    importance_score=self._importance_for_text(text, base=0.72),
                    status="ongoing",
                    followup_at=datetime.now() + timedelta(days=1),
                )
            )

        if any(token in text for token in ("吵架", "分手", "家人", "朋友", "室友")) and any(
            token in text for token in NEGATIVE_EVENT_TOKENS + ("委屈", "难过")
        ):
            candidates.append(
                ImportantMemoryCandidate(
                    event_type="social_event",
                    subject=self._subject_from_text(text, "关系上的事"),
                    detail=text,
                    emotion_tag="hurt",
                    importance_score=self._importance_for_text(text, base=0.8),
                    status="open",
                    followup_at=datetime.now() + timedelta(days=1),
                )
            )

        preference_match = re.search(r"我(?:很)?喜欢([^，。！!?,]{1,20})", text)
        if preference_match:
            candidates.append(
                ImportantMemoryCandidate(
                    event_type="stable_preference",
                    subject=f"喜欢{preference_match.group(1).strip()}",
                    detail=text,
                    emotion_tag="happy",
                    importance_score=self._importance_for_text(text, base=0.64),
                    status="stable",
                    followup_at=None,
                )
            )

        expectation_match = re.search(r"(?:期待|想|等)([^，。！!?,]{1,20})(?:上线|发布|开始|到来)?", text)
        if expectation_match and any(token in text for token in ("期待", "想", "等")):
            subject = expectation_match.group(1).strip()
            if subject:
                candidates.append(
                    ImportantMemoryCandidate(
                        event_type="positive_expectation",
                        subject=subject,
                        detail=text,
                        emotion_tag="excited",
                        importance_score=self._importance_for_text(text, base=0.68),
                        status="celebration",
                        followup_at=datetime.now() + timedelta(days=1),
                    )
                )

        recurring_stressor_match = re.search(r"(?:最近|一直|总是|经常).{0,8}(作业|考试|项目|工作|论文|人际)", text)
        if recurring_stressor_match and any(token in text for token in NEGATIVE_EVENT_TOKENS):
            subject = f"最近常被{recurring_stressor_match.group(1)}困扰"
            candidates.append(
                ImportantMemoryCandidate(
                    event_type="recurring_stressor",
                    subject=subject,
                    detail=text,
                    emotion_tag="stress",
                    importance_score=self._importance_for_text(text, base=0.83),
                    status="ongoing",
                    followup_at=datetime.now() + timedelta(hours=20),
                )
            )

        return self._dedupe_candidates(candidates)

    def _emotion_for_text(self, text: str) -> str:
        if any(token in text for token in NEGATIVE_EVENT_TOKENS):
            return "stress"
        if any(token in text for token in POSITIVE_EVENT_TOKENS):
            return "happy"
        return "neutral"

    def _importance_for_text(self, text: str, base: float) -> float:
        score = base
        if self._mentions_future(text):
            score += 0.08
        if any(token in text for token in NEGATIVE_EVENT_TOKENS):
            score += 0.08
        if any(token in text for token in ("很", "特别", "真的", "一直", "总是", "终于")):
            score += 0.04
        return min(0.98, score)

    def _followup_time(self, text: str, preferred_hours: int = 24) -> datetime | None:
        now = datetime.now()
        if "明天" in text:
            return now + timedelta(days=1)
        if "后天" in text:
            return now + timedelta(days=2)
        if any(token in text for token in ("今晚", "今天")):
            return now + timedelta(hours=preferred_hours)
        return now + timedelta(hours=preferred_hours)

    def _mentions_future(self, text: str) -> bool:
        return any(token in text for token in ("明天", "后天", "下周", "待会", "今晚", "马上", "要"))

    def _subject_from_text(self, text: str, fallback: str) -> str:
        text = text.strip()
        if len(text) <= 20:
            return text
        return fallback

    def _dedupe_candidates(self, candidates: list[ImportantMemoryCandidate]) -> list[ImportantMemoryCandidate]:
        unique: dict[tuple[str, str], ImportantMemoryCandidate] = {}
        for candidate in candidates:
            key = (candidate.event_type, candidate.subject)
            existing = unique.get(key)
            if existing is None or candidate.importance_score > existing.importance_score:
                unique[key] = candidate
        return list(unique.values())
