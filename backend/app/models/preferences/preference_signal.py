"""PreferenceSignal — persisted user preference signal.

One row per (user_id, signal_key). Updated via EMA aggregation,
decayed via exponential half-life. Used by adaptive scoring and
intervention to modulate recommendations.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PreferenceSignal(Base):
    """User preference signal extracted from behavior events.

    One row per (user_id, signal_key). Updated by SignalAggregator.
    Decayed by SignalDecay. Read by PreferenceProfileBuilder.
    """

    __tablename__ = "preference_signals"

    __table_args__ = (
        Index("idx_ps_user_key", "user_id", "signal_key", unique=True),
        Index("idx_ps_user_id", "user_id"),
        {"comment": "User preference signals extracted from behavior events"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to users",
    )
    signal_key: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Signal key from closed taxonomy",
    )
    value: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Signal value 0.0-1.0",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Confidence 0.0-1.0 based on observation count and decay",
    )
    observation_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
        comment="Number of observations contributing to this signal",
    )
    last_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="Last time this signal was updated by aggregation",
    )
    decay_rate: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Half-life in days for exponential decay",
    )
    derived_from: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="List of behavior event IDs that contributed to this signal",
    )
    stability_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Stability score 0.0-1.0 (how consistent the signal is)",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        onupdate=func.now(),
        nullable=True,
    )

    def __repr__(self) -> str:
        return (
            f"<PreferenceSignal user_id={self.user_id} "
            f"key={self.signal_key} value={self.value:.2f} "
            f"confidence={self.confidence:.2f}>"
        )
