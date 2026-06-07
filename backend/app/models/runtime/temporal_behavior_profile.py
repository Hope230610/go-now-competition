"""TemporalBehaviorProfile — time-based behavioral pattern model.

Stores user activity patterns by hour-of-day and day-of-week,
session frequency, and active hours. Used by temporal intelligence
layer to apply temporal weighting to recommendations.

Governance: per-user isolation enforced. No cross-user temporal
inference. Data is behavioral, not engagement-optimized.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class TemporalBehaviorProfile(Base):
    """Per-user temporal behavioral profile.

    One row per user. Created after ≥10 sessions across ≥3 days.
    Updated by temporal intelligence service.
    """

    __tablename__ = "temporal_behavior_profiles"

    __table_args__ = (
        Index("idx_tbp_user_id", "user_id", unique=True),
        Index("idx_tbp_confidence", "confidence"),
        {"comment": "Temporal behavioral profiles — P3.3"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    time_of_day_matrix: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="24-slot vector: activity probability by hour",
    )
    day_of_week_matrix: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="7-slot vector: activity probability by day of week",
    )
    session_frequency: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Average sessions per week over last 30 days",
    )
    active_hours: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Hours with >0.1 activity probability",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Profile confidence based on observation count",
    )
    last_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<TemporalBehaviorProfile user_id={self.user_id} "
            f"freq={self.session_frequency:.2f} "
            f"conf={self.confidence:.2f}>"
        )
