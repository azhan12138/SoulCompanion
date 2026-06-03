"""Application service wiring."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
import os
from uuid import uuid4

from soulcompanion.config import Settings
from soulcompanion.emotion_engine import EmotionState
from soulcompanion.llm_gateway import build_provider
from soulcompanion.observability import log_event
from soulcompanion.orchestrator import ConversationOrchestrator
from soulcompanion.proactive_module import ProactiveService, RuntimeSignals
from soulcompanion.storage import SQLiteRepository
from soulcompanion.summary.daily import DailySummaryService
from soulcompanion.summary.exporter import DailySummaryExporter


NEGATIVE_PROACTIVE_TOKENS = (
    "难过",
    "伤心",
    "想哭",
    "委屈",
    "崩",
    "崩溃",
    "焦虑",
    "压力",
    "难受",
    "考砸",
    "没考好",
    "失败",
    "很累",
)


class SoulCompanionService:
    """Facade for UI/CLI callers."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._repository = SQLiteRepository(settings.db_path)
        self._repository.init_schema()
        self._proactive_service = ProactiveService(self._repository)
        self._daily_summary_service: DailySummaryService | None = None
        self._daily_summary_exporter = DailySummaryExporter()
        self.update_settings(settings)

    def update_settings(self, settings: Settings) -> None:
        self._settings = settings
        provider = build_provider(settings)
        self._orchestrator = ConversationOrchestrator(
            repository=self._repository,
            provider=provider,
            model_name=settings.model_name,
            temperature=settings.temperature,
        )
        self._daily_summary_service = DailySummaryService(self._repository, provider=provider)

    def start_new_conversation(self) -> str:
        new_session_id = f"session-{uuid4().hex[:12]}"
        self.update_settings(replace(self._settings, session_id=new_session_id))
        log_event(
            "conversation.new_session",
            {
                "session_id": new_session_id,
                "provider": self._settings.provider,
                "model_name": self._settings.model_name,
            },
        )
        return "这次我们从一张新的小纸页开始聊啦。"

    def handle_user_text(self, text: str) -> str:
        command = text.strip().lower()
        if command in {"/summary", "今日总结", "今日陪伴总结"}:
            summary_text = self.get_daily_summary_text()
            return summary_text or "今天还没有形成陪伴总结。我们先聊一会儿，我再帮你整理。"

        output = self._orchestrator.handle_message(
            session_id=self._settings.session_id,
            user_text=text,
        )
        log_event(
            "conversation.turn",
            {
                "session_id": self._settings.session_id,
                "user_text_length": len(text),
                "assistant_text_length": len(output.assistant_text),
                "emotion": output.emotion_state.to_dict(),
                "important_memory_count": len(output.important_memory_ids),
                "recall_memory_id": output.recall_memory_id,
                "conversation_mode": output.conversation_mode,
            },
        )

        proactive: str | None = None
        if not self._should_suppress_proactive(text=text, conversation_mode=output.conversation_mode):
            proactive = self._proactive_service.maybe_generate(
                session_id=self._settings.session_id,
                signals=self._collect_runtime_signals(output.emotion_state),
            )
        self.refresh_daily_summary()
        if proactive:
            log_event(
                "proactive.triggered",
                {"session_id": self._settings.session_id, "message": proactive},
            )
            return f"{output.assistant_text}\n\n{proactive}"
        return output.assistant_text

    def refresh_daily_summary(self, summary_date: date | None = None) -> str | None:
        if self._daily_summary_service is None:
            return None
        result = self._daily_summary_service.refresh_for_date(
            session_id=self._settings.session_id,
            summary_date=summary_date or date.today(),
        )
        return result.summary_text if result is not None else None

    def export_daily_summary(self, summary_date: date | None = None) -> Path | None:
        if self._daily_summary_service is None:
            return None
        result = self._daily_summary_service.refresh_for_date(
            session_id=self._settings.session_id,
            summary_date=summary_date or date.today(),
        )
        if result is None:
            return None
        export_path = self._daily_summary_exporter.export(result)
        log_event(
            "summary.exported",
            {
                "session_id": self._settings.session_id,
                "summary_date": result.summary_date.isoformat(),
                "path": str(export_path),
            },
        )
        return export_path

    def get_daily_summary_text(self, summary_date: date | None = None) -> str | None:
        target_date = summary_date or date.today()
        summary = self._repository.load_daily_summary(self._settings.session_id, target_date)
        if summary is None:
            return self.refresh_daily_summary(target_date)
        return str(summary["summary_text"])

    def _collect_runtime_signals(self, emotion_state: EmotionState) -> RuntimeSignals:
        now = datetime.now()
        hour = now.hour
        cpu_count = os.cpu_count() or 1
        if hasattr(os, "getloadavg"):
            load = os.getloadavg()[0] / cpu_count
        else:
            load = 0.0
        normalized_load = max(0.0, min(1.0, float(load)))
        due_event_count = len(
            self._repository.list_due_important_memories(self._settings.session_id, now=now, limit=5)
        )
        return RuntimeSignals(
            hour=hour,
            cpu_load=normalized_load,
            closeness=emotion_state.closeness,
            mood=emotion_state.mood,
            energy=emotion_state.energy,
            recent_negative_turns=self._repository.count_recent_negative_turns(self._settings.session_id, limit=4),
            turns_today=self._repository.count_turns_for_date(self._settings.session_id, date.today()),
            due_event_count=due_event_count,
        )

    def _should_suppress_proactive(self, text: str, conversation_mode: str) -> bool:
        normalized = text.strip().lower()
        if conversation_mode in {"comfort_first", "low_energy_short_reply"}:
            return True
        return any(token in normalized for token in NEGATIVE_PROACTIVE_TOKENS)
