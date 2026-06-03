"""Emotion state machine."""

from __future__ import annotations

from dataclasses import dataclass


def _clamp(value: float, minimum: float = 0.0, maximum: float = 1.0) -> float:
    return max(minimum, min(maximum, value))


@dataclass(frozen=True)
class EmotionState:
    """Continuous emotional state vector."""

    closeness: float
    mood: float
    energy: float

    @staticmethod
    def from_dict(raw: dict[str, float]) -> "EmotionState":
        return EmotionState(
            closeness=float(raw["closeness"]),
            mood=float(raw["mood"]),
            energy=float(raw["energy"]),
        )

    def to_dict(self) -> dict[str, float]:
        return {
            "closeness": self.closeness,
            "mood": self.mood,
            "energy": self.energy,
        }

    def evolve(self, user_text: str, assistant_text: str) -> "EmotionState":
        supportive_tokens = ("谢谢", "辛苦", "开心", "喜欢", "陪", "真好", "安心")
        stressful_tokens = ("烦", "累", "崩", "焦虑", "难受", "压力", "失眠", "加班")
        lonely_tokens = ("孤独", "孤单", "没人", "一个人", "不想说话")
        positive_tokens = ("开心", "高兴", "满足", "顺利", "喜欢", "期待")
        private_share_tokens = ("我叫", "我是", "我喜欢", "我不喜欢", "最近", "一直", "经常")
        rejection_tokens = ("别管我", "不用", "算了", "不想聊", "别说了")

        closeness_delta = 0.04 if any(token in user_text for token in supportive_tokens) else 0.01
        if any(token in user_text for token in lonely_tokens):
            closeness_delta += 0.02
        if any(token in user_text for token in private_share_tokens):
            closeness_delta += 0.03
        if any(token in assistant_text for token in ("记得", "上次", "之前", "陪你")):
            closeness_delta += 0.01
        if any(token in user_text for token in rejection_tokens):
            closeness_delta -= 0.04

        mood_delta = 0.02
        if any(token in user_text for token in stressful_tokens):
            mood_delta -= 0.06
        if any(token in user_text for token in lonely_tokens):
            mood_delta -= 0.04
        if any(token in user_text for token in positive_tokens):
            mood_delta += 0.04
        if "休息" in assistant_text or "抱抱" in assistant_text or "陪" in assistant_text:
            mood_delta += 0.02

        energy_delta = 0.01
        if any(token in user_text for token in stressful_tokens):
            energy_delta -= 0.03
        if "熬夜" in user_text or "睡不着" in user_text:
            energy_delta -= 0.04

        return EmotionState(
            closeness=_clamp(self.closeness + closeness_delta),
            mood=_clamp(self.mood + mood_delta),
            energy=_clamp(self.energy + energy_delta),
        )

    def style_hint(self) -> str:
        if self.mood < 0.35:
            return "gentle_care"
        if self.energy < 0.35:
            return "short_soft"
        if self.closeness > 0.78:
            return "trusted_companion"
        if self.closeness > 0.58:
            return "close_friend"
        return "neutral_warm"

    def relationship_stage(self) -> str:
        if self.closeness >= 0.8:
            return "亲密陪伴期"
        if self.closeness >= 0.6:
            return "信任期"
        if self.closeness >= 0.38:
            return "熟悉期"
        return "初识期"

    def visible_mood(self) -> str:
        if self.mood < 0.3:
            return "很担心"
        if self.mood < 0.45:
            return "轻声陪伴"
        if self.energy < 0.35:
            return "安静守着"
        if self.mood > 0.72:
            return "开心摇尾巴"
        return "温暖待机"
