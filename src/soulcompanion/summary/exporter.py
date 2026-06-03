"""Summary export helpers."""

from __future__ import annotations

from pathlib import Path

from soulcompanion.summary.daily import DailySummaryResult


class DailySummaryExporter:
    """Export a generated summary to markdown."""

    def __init__(self, base_dir: Path | str = Path("./data/daily_logs")) -> None:
        self._base_dir = Path(base_dir)

    def export(self, result: DailySummaryResult) -> Path:
        self._base_dir.mkdir(parents=True, exist_ok=True)
        file_path = self._base_dir / f"{result.summary_date.isoformat()}.md"
        file_path.write_text(self._render_markdown(result), encoding="utf-8")
        return file_path

    def _render_markdown(self, result: DailySummaryResult) -> str:
        overview = result.overview
        key_topics = overview.get("key_topics", [])
        turn_count = overview.get("turn_count", 0)
        key_topics_section = self._render_list(key_topics)
        followups_section = self._render_list(result.followup_items)
        return (
            f"# SoulCompanion Daily Log - {result.summary_date.isoformat()}\n\n"
            f"## 今日陪伴总结\n{result.summary_text}\n\n"
            f"## 概览\n"
            f"- 对话轮数：{turn_count}\n"
            f"- 情绪趋势：{result.mood_trend}\n\n"
            f"## 今天记住的事\n{key_topics_section}\n\n"
            f"## 后续留意\n{followups_section}\n"
        )

    def _render_list(self, items: list[str]) -> str:
        if not items:
            return "- （无）"
        return "\n".join(f"- {item}" for item in items)
