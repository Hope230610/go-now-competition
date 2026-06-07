"""BehaviorAffordance — 地点行为能力，定义地点支持的行为类型。

Tracks what behaviors a place supports (e.g., solo_sit, study_work),
used by ScenePlaceMatcher to find places that fit scene requirements.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, Float, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin


class BehaviorAffordance(Base, TimestampMixin):
    """BehaviorAffordance — place behavior capability.

    Each record indicates that a place supports a specific behavior type.
    Confidence indicates how certain we are about this affordance.
    Source tracks how the affordance was determined.
    """

    __tablename__ = "behavior_affordances"

    __table_args__ = (
        UniqueConstraint(
            "place_id", "affordance_type",
            name="uq_behavior_affordances_pair",
        ),
        Index("idx_behavior_affordances_place", "place_id"),
        Index("idx_behavior_affordances_type", "affordance_type"),
        {"comment": "Place behavior capabilities for scene matching"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True,
    )
    place_id: Mapped[int] = mapped_column(
        ForeignKey("places.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to places table",
    )
    affordance_type: Mapped[str] = mapped_column(
        String(30), nullable=False,
        comment="Behavior type: solo_sit/quiet_eat/walk_through/browse_social/study_work/photograph/rest_nap",
    )
    confidence: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.8,
        comment="Confidence in this affordance [0.0, 1.0]",
    )
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default="seed",
        comment="Affordance source: seed/inferred/feedback",
    )

    def __repr__(self) -> str:
        return f"<BehaviorAffordance place_id={self.place_id} type={self.affordance_type!r}>"
