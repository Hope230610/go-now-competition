"""RecoveryCycleProfile — longitudinal emotional recovery cycle model.

Tracks recovery velocity, duration, relapse intervals, stabilization
windows, and resilience score across sessions. Updated by
RecoveryCycleEngine after each session pair analysis.

Governance: recovery metrics are behavioral patterns, not clinical
assessments. No mental health diagnosis or prediction.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, Integer, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class RecoveryCycleProfile(Base):
    """Per-user recovery cycle profile.

    One row per user. Created after ≥3 emotion sessions.
    Updated by recovery_cycle_engine.
    """

    __tablename__ = "recovery_cycle_profiles"

    __table_args__ = (
        Index("idx_rcp_user_id", "user_id", unique=True),
        Index("idx_rcp_confidence", "confidence"),
        {"comment": "Longitudinal recovery cycle profiles — P3.3"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    recovery_velocity: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="EMA of positive emotion deltas (0.0-0.8)",
    )
    recovery_duration: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Avg sessions between negative and first positive state",
    )
    relapse_interval: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="EMA of sessions between positive and next negative state",
    )
    stabilization_window: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
        comment="Longest consecutive session count with variance < 0.15",
    )
    resilience_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Ratio of successful recoveries to total attempts (0.0-1.0)",
    )
    session_pair_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
        comment="Total session pairs analyzed",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="min(0.9, session_pair_count / 10)",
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
            f"<RecoveryCycleProfile user_id={self.user_id} "
            f"velocity={self.recovery_velocity:.2f} "
            f"resilience={self.resilience_score:.2f}>"
        )
