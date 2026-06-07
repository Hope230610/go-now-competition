"""EmotionSceneRule — 情绪到场景的确定性映射规则。

Defines deterministic rules that map emotion tags + intensity ranges
to scene candidates with base confidence scores. Used by
SceneResolutionService for auditable, tunable scene resolution.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, Float, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin


class EmotionSceneRule(Base, TimestampMixin):
    """EmotionSceneRule — deterministic emotion-to-scene mapping.

    Each rule maps an emotion tag within an intensity range to a scene
    candidate with a base confidence score. Multiple rules can map the
    same emotion to different scenes, producing ranked candidates.
    """

    __tablename__ = "emotion_scene_rules"

    __table_args__ = (
        Index("idx_emotion_scene_rules_tag", "emotion_tag"),
        Index("idx_emotion_scene_rules_scene", "scene_id"),
        {"comment": "Deterministic rules mapping emotions to scenes"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True,
    )
    emotion_tag: Mapped[str] = mapped_column(
        String(30), nullable=False,
        comment="Emotion label (e.g. 疲劳, 压力, 无聊)",
    )
    intensity_min: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0,
        comment="Minimum intensity for this rule (0.0-10.0)",
    )
    intensity_max: Mapped[float] = mapped_column(
        Float, nullable=False, default=10.0,
        comment="Maximum intensity for this rule (0.0-10.0)",
    )
    scene_id: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="Target scene identifier",
    )
    base_confidence: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.5,
        comment="Base confidence when this rule matches [0.0, 1.0]",
    )
    weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=1.0,
        comment="Weight multiplier for scoring [0.0, 2.0]",
    )

    def __repr__(self) -> str:
        return (
            f"<EmotionSceneRule {self.emotion_tag} "
            f"[{self.intensity_min}-{self.intensity_max}] → "
            f"{self.scene_id} ({self.base_confidence})>"
        )
