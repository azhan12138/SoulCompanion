"""SQLite repository implementation."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
import json
import sqlite3
from typing import Any, Iterator

from soulcompanion.storage.schema import SCHEMA_SQL


NEGATIVE_TOKENS = ("烦", "累", "崩", "焦虑", "难受", "压力", "失眠", "加班", "孤独", "孤单")


def _clean_text(text: str) -> str:
    return text.encode("utf-8", errors="ignore").decode("utf-8")


class SQLiteRepository:
    """Repository for conversation and state persistence."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self._db_path)
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def init_schema(self) -> None:
        with self._connect() as connection:
            connection.executescript(SCHEMA_SQL)
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(emotion_state)").fetchall()
            }
            if columns and "session_id" not in columns:
                connection.execute("DROP TABLE emotion_state")
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS emotion_state (
                        session_id TEXT PRIMARY KEY,
                        closeness REAL NOT NULL,
                        mood REAL NOT NULL,
                        energy REAL NOT NULL,
                        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                    """
                )

    def save_turn(
        self,
        session_id: str,
        user_message: str,
        assistant_message: str,
        memory_context: str,
        emotion_snapshot: dict[str, float],
        model_name: str,
        temperature: float,
        token_usage: int | None = None,
    ) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO conversation_turns (
                    session_id, user_message, assistant_message, memory_context,
                    emotion_snapshot, model_name, temperature, token_usage
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    _clean_text(user_message),
                    _clean_text(assistant_message),
                    _clean_text(memory_context),
                    json.dumps(emotion_snapshot, ensure_ascii=False),
                    model_name,
                    temperature,
                    token_usage,
                ),
            )
            return int(cursor.lastrowid)

    def list_recent_turns(self, session_id: str, limit: int = 6) -> list[dict[str, str]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, user_message, assistant_message, created_at
                FROM conversation_turns
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        ordered_rows = list(reversed(rows))
        return [
            {
                "id": row[0],
                "user_message": row[1],
                "assistant_message": row[2],
                "created_at": row[3],
            }
            for row in ordered_rows
        ]

    def list_turns_for_date(self, session_id: str, summary_date: date) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, user_message, assistant_message, emotion_snapshot, created_at
                FROM conversation_turns
                WHERE session_id = ? AND DATE(created_at) = ?
                ORDER BY id ASC
                """,
                (session_id, summary_date.isoformat()),
            ).fetchall()
        return [
            {
                "id": row[0],
                "user_message": row[1],
                "assistant_message": row[2],
                "emotion_snapshot": json.loads(row[3]),
                "created_at": row[4],
            }
            for row in rows
        ]

    def count_turns_for_date(self, session_id: str, summary_date: date) -> int:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(1)
                FROM conversation_turns
                WHERE session_id = ? AND DATE(created_at) = ?
                """,
                (session_id, summary_date.isoformat()),
            ).fetchone()
        return int(row[0]) if row is not None else 0

    def count_recent_negative_turns(self, session_id: str, limit: int = 4) -> int:
        turns = self.list_recent_turns(session_id=session_id, limit=limit)
        return sum(1 for turn in turns if any(token in turn["user_message"] for token in NEGATIVE_TOKENS))

    def get_last_interaction_time(self, session_id: str) -> datetime | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT created_at
                FROM conversation_turns
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (session_id,),
            ).fetchone()
        if row is None:
            return None
        return datetime.strptime(row[0], "%Y-%m-%d %H:%M:%S")

    def load_emotion_state(self, session_id: str) -> dict[str, float]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT closeness, mood, energy FROM emotion_state WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if row is None:
            return {"closeness": 0.2, "mood": 0.5, "energy": 0.8}
        return {"closeness": float(row[0]), "mood": float(row[1]), "energy": float(row[2])}

    def save_emotion_state(self, session_id: str, state: dict[str, float]) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO emotion_state (session_id, closeness, mood, energy)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    closeness=excluded.closeness,
                    mood=excluded.mood,
                    energy=excluded.energy,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (session_id, state["closeness"], state["mood"], state["energy"]),
            )

    def save_memory_item(self, session_id: str, text: str, tags: list[str]) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO memory_items (session_id, text, tags)
                VALUES (?, ?, ?)
                """,
                (session_id, _clean_text(text), json.dumps(tags, ensure_ascii=False)),
            )

    def list_memory_items(self, session_id: str, limit: int = 80) -> list[dict[str, object]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, text, tags, created_at
                FROM memory_items
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        return [
            {
                "id": row[0],
                "text": row[1],
                "tags": json.loads(row[2]),
                "created_at": row[3],
            }
            for row in rows
        ]

    def upsert_profile_item(
        self,
        session_id: str,
        profile_key: str,
        profile_value: str,
        confidence: float,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO user_profile (session_id, profile_key, profile_value, confidence)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id, profile_key) DO UPDATE SET
                    profile_value=excluded.profile_value,
                    confidence=MAX(user_profile.confidence, excluded.confidence),
                    updated_at=CURRENT_TIMESTAMP
                """,
                (session_id, profile_key, profile_value, confidence),
            )

    def list_profile_items(self, session_id: str, limit: int = 10) -> list[dict[str, object]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT profile_key, profile_value, confidence, updated_at
                FROM user_profile
                WHERE session_id = ?
                ORDER BY confidence DESC, updated_at DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        return [
            {
                "profile_key": row[0],
                "profile_value": row[1],
                "confidence": float(row[2]),
                "updated_at": row[3],
            }
            for row in rows
        ]

    def list_profile_items_for_date(self, session_id: str, target_date: date, limit: int = 10) -> list[dict[str, object]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT profile_key, profile_value, confidence, updated_at
                FROM user_profile
                WHERE session_id = ? AND DATE(updated_at) = ?
                ORDER BY updated_at DESC, confidence DESC
                LIMIT ?
                """,
                (session_id, target_date.isoformat(), limit),
            ).fetchall()
        return [
            {
                "profile_key": row[0],
                "profile_value": row[1],
                "confidence": float(row[2]),
                "updated_at": row[3],
            }
            for row in rows
        ]

    def save_important_memory(
        self,
        session_id: str,
        event_type: str,
        subject: str,
        detail: str,
        emotion_tag: str,
        importance_score: float,
        status: str,
        followup_at: datetime | None,
        source_turn_id: int | None,
    ) -> int:
        normalized_subject = _clean_text(subject.strip())
        with self._connect() as connection:
            existing = connection.execute(
                """
                SELECT id, importance_score, detail, emotion_tag, status, followup_at
                FROM important_memories
                WHERE session_id = ? AND event_type = ? AND subject = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (session_id, event_type, normalized_subject),
            ).fetchone()
            if existing is not None:
                updated_importance = max(float(existing[1]), importance_score)
                merged_detail = _clean_text(detail.strip()) or existing[2]
                merged_emotion = emotion_tag or existing[3]
                merged_status = status or existing[4]
                merged_followup = (
                    followup_at.strftime("%Y-%m-%d %H:%M:%S") if followup_at is not None else existing[5]
                )
                connection.execute(
                    """
                    UPDATE important_memories
                    SET detail = ?, emotion_tag = ?, importance_score = ?, status = ?,
                        followup_at = ?, source_turn_id = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        merged_detail,
                        merged_emotion,
                        updated_importance,
                        merged_status,
                        merged_followup,
                        source_turn_id,
                        existing[0],
                    ),
                )
                return int(existing[0])

            cursor = connection.execute(
                """
                INSERT INTO important_memories (
                    session_id, event_type, subject, detail, emotion_tag,
                    importance_score, status, followup_at, source_turn_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    event_type,
                    normalized_subject,
                    _clean_text(detail.strip()),
                    emotion_tag,
                    importance_score,
                    status,
                    followup_at.strftime("%Y-%m-%d %H:%M:%S") if followup_at is not None else None,
                    source_turn_id,
                ),
            )
            return int(cursor.lastrowid)

    def list_important_memories(self, session_id: str, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, event_type, subject, detail, emotion_tag, importance_score,
                       status, followup_at, last_recalled_at, recall_count, source_turn_id,
                       created_at, updated_at
                FROM important_memories
                WHERE session_id = ?
                ORDER BY importance_score DESC, updated_at DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        return [self._important_memory_from_row(row) for row in rows]

    def list_due_important_memories(
        self,
        session_id: str,
        now: datetime,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, event_type, subject, detail, emotion_tag, importance_score,
                       status, followup_at, last_recalled_at, recall_count, source_turn_id,
                       created_at, updated_at
                FROM important_memories
                WHERE session_id = ?
                  AND followup_at IS NOT NULL
                  AND followup_at <= ?
                  AND status IN ('upcoming', 'ongoing', 'open', 'celebration')
                ORDER BY importance_score DESC, followup_at ASC
                LIMIT ?
                """,
                (session_id, now.strftime("%Y-%m-%d %H:%M:%S"), limit),
            ).fetchall()
        return [self._important_memory_from_row(row) for row in rows]

    def mark_important_memory_recalled(self, memory_id: int, recalled_at: datetime | None = None) -> None:
        timestamp = (recalled_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE important_memories
                SET recall_count = recall_count + 1,
                    last_recalled_at = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (timestamp, memory_id),
            )

    def save_daily_summary(
        self,
        session_id: str,
        summary_date: date,
        overview: dict[str, Any],
        summary_text: str,
        mood_trend: str,
        followup_items: list[str],
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO daily_summaries (
                    session_id, summary_date, overview_json, summary_text, mood_trend, followup_items_json
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id, summary_date) DO UPDATE SET
                    overview_json=excluded.overview_json,
                    summary_text=excluded.summary_text,
                    mood_trend=excluded.mood_trend,
                    followup_items_json=excluded.followup_items_json,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (
                    session_id,
                    summary_date.isoformat(),
                    json.dumps(overview, ensure_ascii=False),
                    _clean_text(summary_text),
                    mood_trend,
                    json.dumps(followup_items, ensure_ascii=False),
                ),
            )

    def load_daily_summary(self, session_id: str, summary_date: date) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, summary_date, overview_json, summary_text, mood_trend,
                       followup_items_json, created_at, updated_at
                FROM daily_summaries
                WHERE session_id = ? AND summary_date = ?
                LIMIT 1
                """,
                (session_id, summary_date.isoformat()),
            ).fetchone()
        if row is None:
            return None
        return {
            "id": row[0],
            "summary_date": row[1],
            "overview": json.loads(row[2]),
            "summary_text": row[3],
            "mood_trend": row[4],
            "followup_items": json.loads(row[5]),
            "created_at": row[6],
            "updated_at": row[7],
        }

    def list_daily_summaries(self, session_id: str, limit: int = 7) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, summary_date, overview_json, summary_text, mood_trend,
                       followup_items_json, created_at, updated_at
                FROM daily_summaries
                WHERE session_id = ?
                ORDER BY summary_date DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        return [
            {
                "id": row[0],
                "summary_date": row[1],
                "overview": json.loads(row[2]),
                "summary_text": row[3],
                "mood_trend": row[4],
                "followup_items": json.loads(row[5]),
                "created_at": row[6],
                "updated_at": row[7],
            }
            for row in rows
        ]

    def save_proactive_event(
        self,
        trigger_reason: str,
        message: str,
        sent: bool,
        user_feedback: str | None = None,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO proactive_events (trigger_reason, message, sent, user_feedback)
                VALUES (?, ?, ?, ?)
                """,
                (trigger_reason, message, 1 if sent else 0, user_feedback),
            )

    def list_proactive_events_for_date(self, summary_date: date) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT trigger_reason, message, sent, user_feedback, created_at
                FROM proactive_events
                WHERE DATE(created_at) = ?
                ORDER BY id ASC
                """,
                (summary_date.isoformat(),),
            ).fetchall()
        return [
            {
                "trigger_reason": row[0],
                "message": row[1],
                "sent": bool(row[2]),
                "user_feedback": row[3],
                "created_at": row[4],
            }
            for row in rows
        ]

    def count_proactive_events_since(self, since: datetime) -> int:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(1)
                FROM proactive_events
                WHERE created_at >= ?
                """,
                (since.strftime("%Y-%m-%d %H:%M:%S"),),
            ).fetchone()
        return int(row[0]) if row is not None else 0

    def count_recent_proactive_events(
        self,
        reason_prefix: str,
        since: datetime,
    ) -> int:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(1)
                FROM proactive_events
                WHERE created_at >= ? AND trigger_reason LIKE ?
                """,
                (since.strftime("%Y-%m-%d %H:%M:%S"), f"{reason_prefix}%"),
            ).fetchone()
        return int(row[0]) if row is not None else 0

    def get_last_proactive_event_time(self) -> datetime | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT created_at
                FROM proactive_events
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()
        if row is None:
            return None
        return datetime.strptime(row[0], "%Y-%m-%d %H:%M:%S")

    def _important_memory_from_row(self, row: tuple[Any, ...]) -> dict[str, Any]:
        return {
            "id": row[0],
            "event_type": row[1],
            "subject": row[2],
            "detail": row[3],
            "emotion_tag": row[4],
            "importance_score": float(row[5]),
            "status": row[6],
            "followup_at": row[7],
            "last_recalled_at": row[8],
            "recall_count": int(row[9]),
            "source_turn_id": row[10],
            "created_at": row[11],
            "updated_at": row[12],
        }
