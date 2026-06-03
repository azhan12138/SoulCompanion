"""Short-term memory helpers."""

from __future__ import annotations


def build_short_term_context(turns: list[dict[str, str]]) -> str:
    """Build short-term memory context from recent turns."""
    lines: list[str] = []
    for turn in turns:
        lines.append(f"用户: {turn['user_message']}")
        lines.append(f"桌宠: {turn['assistant_message']}")
    return "\n".join(lines)

