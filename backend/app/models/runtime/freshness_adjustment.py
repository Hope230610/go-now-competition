"""FreshnessAdjustmentRecord — per-session freshness scoring decision.

Records the FreshnessAdjustment applied during each recommendation cycle
for observability and replay.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class FreshnessAdjustmentRecord(Base, IDMixin, TimestampMixin):
    """Per-session freshness adjustment record.

    One row per session where FreshnessService computed an adjustment.
    Used by RecommendationReplayService for lifecycle replay.
    """

    __tablename__ = "freshness_adjustments"

    __table_args__ = (
        Index("idx_fa_user_session", "user_id", "session_id"),
        Index("idx_fa_computed_at", "computed_at"),
        {"comment": "Per-session freshness adjustment — P3.1 anti-repetition"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        comment="FK to users",
    )
    session_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        comment="FK to emotion_sessions",
    )
    repetition_penalty: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Repetition penalty applied (0.0-0.15)",
    )
    diversity_boost: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Diversity boost applied (0.0-0.15)",
    )
    novelty_weight: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Novelty weight adjustment (0.0-0.10)",
    )
    freshness_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Overall freshness score (0.0-1.0)",
    )
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="When this adjustment was computed",
    )

    def __repr__(self) -> str:
        return (
            f"<FreshnessAdjustment session_id={self.session_id} "
            f"penalty={self.repetition_penalty} freshness={self.freshness_score}>"
        )
