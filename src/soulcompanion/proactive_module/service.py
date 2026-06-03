"""Proactive engagement service."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from soulcompanion.proactive_module.triggers import TriggerSignals, build_proactive_message, decide_trigger
from soulcompanion.storage import SQLiteRepository


@dataclass(frozen=True)
class RuntimeSignals:
    """Signals used by proactive decision."""

    hour: int
    cpu_load: float
    closeness: float
    mood: float
    energy: float
    recent_negative_turns: int
    turns_today: int
    due_event_count: int


class ProactiveService:
    """Applies throttling and persistence around trigger decisions."""

    def __init__(
        self,
        repository: SQLiteRepository,
        cooldown_minutes: int = 60,
        daily_limit: int = 4,
    ) -> None:
        self._repository = repository
        self._cooldown_minutes = cooldown_minutes
        self._daily_limit = daily_limit

    def maybe_generate(self, session_id: str, signals: RuntimeSignals) -> str | None:
        decision = decide_trigger(
            TriggerSignals(
                hour=signals.hour,
                cpu_load=signals.cpu_load,
                closeness=signals.closeness,
                mood=signals.mood,
                energy=signals.energy,
                recent_negative_turns=signals.recent_negative_turns,
                turns_today=signals.turns_today,
                due_event_count=signals.due_event_count,
            )
        )
        if not decision.should_send:
            return None

        now = datetime.now()
        recent_count = self._repository.count_proactive_events_since(
            since=now.replace(hour=0, minute=0, second=0, microsecond=0)
        )
        if recent_count >= self._daily_limit:
            return None

        last_event = self._repository.get_last_proactive_event_time()
        if last_event is not None and now - last_event < timedelta(minutes=self._cooldown_minutes):
            return None

        if self._repository.count_recent_proactive_events(decision.reason, since=now - timedelta(hours=12)) > 0:
            return None

        subject = None
        if decision.reason == "event_followup":
            due_events = self._repository.list_due_important_memories(session_id=session_id, now=now, limit=1)
            if due_events:
                subject = str(due_events[0]["subject"])

        message = decision.message or build_proactive_message(decision.reason, subject=subject)
        if not message:
            return None

        self._repository.save_proactive_event(
            trigger_reason=decision.reason,
            message=message,
            sent=True,
        )
        return message
