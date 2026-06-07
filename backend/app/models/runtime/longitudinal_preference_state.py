"""LongitudinalPreferenceState — multi-timescale preference memory.

Stores preference signal states across four timescales:
session (current), short (7d), medium (30d), long (90d).
Each timescale has independent value, confidence, and decay.

Governance: prevents identity locking. All signals are mutable
and subject to decay. Long-term signals represent recent tendencies,
not permanent identity attributes.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

# Allowed timescales — closed set, not extensible at runtime
TIMESCALES = ("session", "short", "medium", "long")


class LongitudinalPreferenceState(Base):
    """Per-user, per-signal-key, per-timescale preference state.

    One row per (user_id, signal_key, timescale).
    Updated by longitudinal preference memory service.
    """

    __tablename__ = "longitudinal_preference_states"

    __table_args__ = (
        Index(
            "idx_lps_user_key_timescale",
            "user_id",
            "signal_key",
            "timescale",
            unique=True,
        ),
        Index("idx_lps_user_id", "user_id"),
        Index("idx_lps_timescale", "timescale"),
        {"comment": "Multi-timescale longitudinal preference states — P3.3"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    signal_key: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Signal key from closed taxonomy",
    )
    timescale: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Timescale: session | short | medium | long",
    )
    value: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Signal value 0.0-1.0",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Confidence 0.0-1.0",
    )
    observation_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
        comment="Number of observations contributing to this state",
    )
    last_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    decay_rate: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Half-life in days for exponential decay (timescale-specific)",
    )
    derived_from: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="List of event/session IDs that contributed",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    # Shadow adaptation: proposed vs active separation
    proposed_value: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Proposed value when WRITE_POLICY=False (shadow adaptation)",
    )
    proposed_confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Proposed confidence when WRITE_POLICY=False",
    )
    proposed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when proposed value was computed",
    )

    def __repr__(self) -> str:
        return (
            f"<LongitudinalPrefState user_id={self.user_id} "
            f"key={self.signal_key} ts={self.timescale} "
            f"val={self.value:.2f} conf={self.confidence:.2f}>"
        )
