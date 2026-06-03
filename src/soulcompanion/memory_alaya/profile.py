"""User profile extraction and summary."""

from __future__ import annotations

import re

from soulcompanion.storage import SQLiteRepository


class ProfileExtractor:
    """Extracts profile features from user utterances."""

    def __init__(self, repository: SQLiteRepository) -> None:
        self._repository = repository

    def update_from_user_text(self, session_id: str, user_text: str) -> None:
        for key, value, confidence in self._extract_pairs(user_text):
            self._repository.upsert_profile_item(
                session_id=session_id,
                profile_key=key,
                profile_value=value,
                confidence=confidence,
            )

    def build_summary(self, session_id: str, max_items: int = 6) -> str:
        items = self._repository.list_profile_items(session_id=session_id, limit=max_items)
        if not items:
            return "（暂无稳定画像）"
        parts = [f"{item['profile_key']}={item['profile_value']}" for item in items]
        return "；".join(parts)

    def _extract_pairs(self, text: str) -> list[tuple[str, str, float]]:
        pairs: list[tuple[str, str, float]] = []

        name_match = re.search(r"我叫([^\s，。！!?,]{1,16})", text)
        if name_match:
            pairs.append(("name", name_match.group(1), 0.95))

        nickname_match = re.search(r"(?:叫我|可以叫我)([^\s，。！!?,]{1,16})", text)
        if nickname_match:
            pairs.append(("nickname", nickname_match.group(1), 0.9))

        identity_match = re.search(r"我是(?:一名|一个)?([^\n，。！!?,]{2,24})(?:，|。|！|!|$)", text)
        if identity_match:
            pairs.append(("identity", identity_match.group(1), 0.75))

        like_match = re.search(r"我喜欢([^\n，。！!?,]{1,30})", text)
        if like_match:
            pairs.append(("likes", like_match.group(1), 0.85))

        dislike_match = re.search(r"我不喜欢([^\n，。！!?,]{1,30})", text)
        if dislike_match:
            pairs.append(("dislikes", dislike_match.group(1), 0.85))

        stress_match = re.search(r"(?:最近|总是|经常|我).*?(?:因为|被)([^\n，。！!?,]{2,30})(?:焦虑|烦|累|困扰|压力大)", text)
        if stress_match:
            pairs.append(("recurring_stressor", stress_match.group(1), 0.78))

        sleep_match = re.search(r"我.*?(凌晨\d{1,2}点|晚上\d{1,2}点|经常熬夜|睡不着|失眠)", text)
        if sleep_match:
            pairs.append(("sleep_pattern", sleep_match.group(1), 0.8))

        return pairs

