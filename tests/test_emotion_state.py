from __future__ import annotations

import unittest

from soulcompanion.emotion_engine import EmotionState


class EmotionStateTest(unittest.TestCase):
    def test_relationship_stage_tracks_closeness(self) -> None:
        self.assertEqual(EmotionState(0.2, 0.5, 0.8).relationship_stage(), "初识期")
        self.assertEqual(EmotionState(0.5, 0.5, 0.8).relationship_stage(), "熟悉期")
        self.assertEqual(EmotionState(0.65, 0.5, 0.8).relationship_stage(), "信任期")
        self.assertEqual(EmotionState(0.85, 0.5, 0.8).relationship_stage(), "亲密陪伴期")

    def test_visible_mood_tracks_mood_and_energy(self) -> None:
        self.assertEqual(EmotionState(0.3, 0.2, 0.8).visible_mood(), "很担心")
        self.assertEqual(EmotionState(0.3, 0.4, 0.8).visible_mood(), "轻声陪伴")
        self.assertEqual(EmotionState(0.3, 0.6, 0.2).visible_mood(), "安静守着")
        self.assertEqual(EmotionState(0.3, 0.8, 0.8).visible_mood(), "开心摇尾巴")


if __name__ == "__main__":
    unittest.main()
