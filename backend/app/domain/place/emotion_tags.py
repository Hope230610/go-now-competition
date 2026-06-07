"""Place Emotion Tags — 8-dimension emotional label system for places.

Provides fine-grained emotional semantics for POIs, extending
the existing SceneProfile 5-dimension model.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass


class PlaceEmotionTag(str, enum.Enum):
    """Emotional dimensions for categorizing places."""
    QUIET = "quiet"
    SOCIAL = "social"
    RECOVERY = "recovery"
    EXPLORATION = "exploration"
    ROMANTIC = "romantic"
    CREATIVE = "creative"
    NATURE = "nature"
    FOODIE = "foodie"


@dataclass(frozen=True)
class PlaceEmotionProfile:
    """Emotional profile for a place with weighted tags."""
    tags: dict[PlaceEmotionTag, float]

    def get(self, tag: PlaceEmotionTag, default: float = 0.5) -> float:
        return self.tags.get(tag, default)

    @classmethod
    def from_scene_profile(
        cls,
        quiet: float,
        social: float,
        recovery: float,
        exploration: float,
        energy: float,
        nature: float = 0.5,
        foodie: float = 0.5,
        creative: float = 0.5,
    ) -> PlaceEmotionProfile:
        """Build from SceneProfile dimension values."""
        romantic = round(0.5 * quiet + 0.5 * (1.0 - social), 3)
        return cls(tags={
            PlaceEmotionTag.QUIET: quiet,
            PlaceEmotionTag.SOCIAL: social,
            PlaceEmotionTag.RECOVERY: recovery,
            PlaceEmotionTag.EXPLORATION: exploration,
            PlaceEmotionTag.ROMANTIC: romantic,
            PlaceEmotionTag.CREATIVE: creative,
            PlaceEmotionTag.NATURE: nature,
            PlaceEmotionTag.FOODIE: foodie,
        })


TAG_CHINESE_LABELS: dict[PlaceEmotionTag, str] = {
    PlaceEmotionTag.QUIET: "安静",
    PlaceEmotionTag.SOCIAL: "社交",
    PlaceEmotionTag.RECOVERY: "恢复",
    PlaceEmotionTag.EXPLORATION: "探索",
    PlaceEmotionTag.ROMANTIC: "浪漫",
    PlaceEmotionTag.CREATIVE: "创意",
    PlaceEmotionTag.NATURE: "自然",
    PlaceEmotionTag.FOODIE: "美食",
}
