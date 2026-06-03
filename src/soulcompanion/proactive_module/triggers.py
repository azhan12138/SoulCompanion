"""Basic proactive trigger skeleton."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TriggerDecision:
    """Decision result for proactive messaging."""

    should_send: bool
    reason: str
    message: str = ""
    event_memory_id: int | None = None


@dataclass(frozen=True)
class TriggerSignals:
    """Structured signals for proactive ranking."""

    hour: int
    cpu_load: float
    closeness: float
    mood: float
    energy: float
    recent_negative_turns: int
    turns_today: int
    due_event_count: int


def decide_trigger(signals: TriggerSignals) -> TriggerDecision:
    """Decide whether to proactively message the user."""
    candidates: list[tuple[float, TriggerDecision]] = []

    if signals.due_event_count > 0 and signals.closeness >= 0.42:
        score = 1.7 + 0.2 * signals.due_event_count + 0.3 * signals.closeness
        candidates.append(
            (
                score,
                TriggerDecision(
                    True,
                    "event_followup",
                    "我刚刚想起你之前提过的一件事。要是你愿意，回来可以慢慢跟我说说后来怎么样了。",
                ),
            )
        )

    if signals.mood < 0.4 or signals.recent_negative_turns >= 2:
        score = 1.4 + (0.45 - signals.mood) + 0.15 * signals.recent_negative_turns
        candidates.append(
            (
                score,
                TriggerDecision(
                    True,
                    "emotional_checkin",
                    "我只是轻轻冒个头。你这阵子像是有点累，如果现在不想展开也没关系，我先陪你缓一缓。",
                ),
            )
        )

    if 22 <= signals.hour or signals.hour <= 2:
        score = 0.9 + max(0.0, signals.cpu_load - 0.45)
        if signals.energy < 0.42:
            score += 0.2
        candidates.append(
            (
                score,
                TriggerDecision(
                    True,
                    "late_night_care",
                    "已经有点晚啦。你如果还在硬撑，我会更想提醒你先松一下肩膀、喝口水。",
                ),
            )
        )

    if signals.closeness >= 0.62 and signals.turns_today <= 1 and signals.mood >= 0.45:
        score = 1.0 + 0.25 * signals.closeness
        candidates.append(
            (
                score,
                TriggerDecision(
                    True,
                    "light_greeting",
                    "我过来打个小招呼。今天如果有一点想说的，我就在旁边听着。",
                ),
            )
        )

    if not candidates:
        return TriggerDecision(False, "no_trigger")

    candidates.sort(key=lambda item: item[0], reverse=True)
    best = candidates[0][1]
    if candidates[0][0] < 1.05:
        return TriggerDecision(False, "no_trigger")
    return best


def build_proactive_message(reason: str, subject: str | None = None) -> str:
    """Map trigger reason to proactive text."""
    if reason == "event_followup":
        if subject:
            return f"我刚刚想起你之前提过的“{subject}”。如果你愿意，后来怎么样了可以慢慢告诉我。"
        return "我刚刚想起你之前提过的一件事。要是你愿意，回来可以慢慢跟我说说后来怎么样了。"
    if reason == "emotional_checkin":
        return "我只是轻轻冒个头。你这阵子像是有点累，如果现在不想展开也没关系，我先陪你缓一缓。"
    if reason == "late_night_care":
        return "已经有点晚啦。你如果还在硬撑，我会更想提醒你先松一下肩膀、喝口水。"
    if reason == "light_greeting":
        return "我过来打个小招呼。今天如果有一点想说的，我就在旁边听着。"
    return ""
