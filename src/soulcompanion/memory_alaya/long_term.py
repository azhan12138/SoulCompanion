"""Long-term memory indexing and retrieval."""

from __future__ import annotations

from dataclasses import dataclass
import re

from soulcompanion.storage import SQLiteRepository


def _tokenize(text: str) -> set[str]:
    return {token for token in re.findall(r"[\u4e00-\u9fffA-Za-z0-9_]+", text.lower()) if token}


@dataclass(frozen=True)
class MemoryCandidate:
    """Retrieved memory candidate."""

    text: str
    tags: list[str]
    score: float


class LongTermMemoryService:
    """Simple long-term memory service backed by SQLite."""

    def __init__(self, repository: SQLiteRepository) -> None:
        self._repository = repository

    def index_turn(self, session_id: str, user_text: str, assistant_text: str) -> None:
        text = f"用户:{user_text}\n桌宠:{assistant_text}"
        tags = self._extract_tags(user_text)
        self._repository.save_memory_item(session_id=session_id, text=text, tags=tags)

    def retrieve(self, session_id: str, query: str, top_k: int = 5) -> list[MemoryCandidate]:
        items = self._repository.list_memory_items(session_id=session_id, limit=80)
        query_tokens = _tokenize(query)
        candidates: list[MemoryCandidate] = []
        for item in items:
            text = item["text"]
            tokens = _tokenize(text)
            overlap = len(tokens & query_tokens)
            emotional_bonus = 1 if any(tag in {"emotion", "stress"} for tag in item["tags"]) else 0
            score = float(overlap * 2 + emotional_bonus)
            if score <= 0:
                continue
            candidates.append(MemoryCandidate(text=text, tags=item["tags"], score=score))
        candidates.sort(key=lambda item: item.score, reverse=True)
        return candidates[:top_k]

    def _extract_tags(self, user_text: str) -> list[str]:
        tags: list[str] = []
        if any(token in user_text for token in ("喜欢", "讨厌", "想要", "叫我", "不喜欢")):
            tags.append("preference")
        if any(token in user_text for token in ("累", "焦虑", "崩", "烦", "难受", "压力", "失眠", "睡不着")):
            tags.append("stress")
            tags.append("emotion")
        if any(token in user_text for token in ("孤独", "孤单", "没人", "一个人")):
            tags.append("loneliness")
            tags.append("emotion")
        if any(token in user_text for token in ("开心", "高兴", "满足", "顺利", "期待")):
            tags.append("emotion")
        if not tags:
            tags.append("daily")
        return tags

