"""Query-aware context compression."""

from __future__ import annotations

import re

EMOTION_TOKENS = ("难过", "开心", "焦虑", "喜欢", "讨厌", "累", "崩", "烦", "高兴")


def _tokenize(text: str) -> set[str]:
    return {token for token in re.findall(r"[\u4e00-\u9fffA-Za-z0-9_]+", text.lower()) if token}


def query_aware_compress(query: str, memory_texts: list[str], max_chars: int = 900) -> str:
    """Compress memory snippets by query relevance and emotional salience."""
    if not memory_texts:
        return ""

    query_tokens = _tokenize(query)
    scored: list[tuple[float, str]] = []
    for text in memory_texts:
        tokens = _tokenize(text)
        overlap = len(query_tokens & tokens)
        emotion_bonus = 1 if any(token in text for token in EMOTION_TOKENS) else 0
        score = float(overlap * 2 + emotion_bonus)
        scored.append((score, text))

    scored.sort(key=lambda item: item[0], reverse=True)

    selected: list[str] = []
    current_length = 0
    for _, text in scored:
        if not text.strip():
            continue
        if current_length + len(text) + 1 > max_chars:
            continue
        selected.append(text.strip())
        current_length += len(text.strip()) + 1
        if current_length >= max_chars:
            break

    return "\n".join(selected)

