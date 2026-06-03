#!/usr/bin/env python3
"""Simple evaluation report for local SQLite data."""

from __future__ import annotations

from pathlib import Path
import sqlite3
import sys


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: scripts/evaluate.py <db_path>")
        return 1

    db_path = Path(sys.argv[1])
    if not db_path.exists():
        print(f"Database not found: {db_path}")
        return 2

    conn = sqlite3.connect(db_path)
    try:
        turn_count = conn.execute("SELECT COUNT(1) FROM conversation_turns").fetchone()[0]
        profile_count = conn.execute("SELECT COUNT(1) FROM user_profile").fetchone()[0]
        memory_count = conn.execute("SELECT COUNT(1) FROM memory_items").fetchone()[0]
        proactive_count = conn.execute("SELECT COUNT(1) FROM proactive_events WHERE sent = 1").fetchone()[0]
        important_memory_count = conn.execute("SELECT COUNT(1) FROM important_memories").fetchone()[0]
        daily_summary_count = conn.execute("SELECT COUNT(1) FROM daily_summaries").fetchone()[0]
    finally:
        conn.close()

    print("SoulCompanion Local Evaluation")
    print(f"- conversation_turns: {turn_count}")
    print(f"- user_profile items: {profile_count}")
    print(f"- memory items: {memory_count}")
    print(f"- important memories: {important_memory_count}")
    print(f"- daily summaries: {daily_summary_count}")
    print(f"- proactive sent: {proactive_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
