"""RewardSignal — unified passive behavior reward per recommendation.

Computed from weighted passive behavior signals (route click, revisit,
favorite, emotional delta, dismiss, rapid close). Score in [-1.0, +1.0].

Governance: reward signals are advisory, not causal. Per-user isolation.
All signals are "associated with" recommendations, not "caused by" them.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class RewardSignal(Base):
    """Per-recommendation reward signal computed from passive behavior."""

    __tablename__ = "reward_signals"

    __table_args__ = (
        Index("idx_rs_user_id", "user_id"),
        Index("idx_rs_computed_at", "computed_at"),
        {"comment": "Passive behavior reward signals — P3-B"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    recommendation_item_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recommendation_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    reward_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Computed reward score [-1.0, +1.0]",
    )
    component_signals: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Breakdown of individual signal contributions",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Confidence in the reward computation [0.0, 1.0]",
    )
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<RewardSignal item_id={self.recommendation_item_id} "
            f"score={self.reward_score:.2f}>"
        )
