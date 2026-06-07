"""RealityReconnectionScore — per-session RRS and RTI scoring.

Stores the computed Reality Reconnection Score per action session.
Internal-only data — never exposed to users via API.

Governance: scores are immutable after session closure. Used exclusively
for intervention strength calibration.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, SmallInteger, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins.id_mixin import IDMixin
from app.models.mixins.timestamp_mixin import TimestampMixin


class RealityReconnectionScore(Base, IDMixin, TimestampMixin):
    """Per-session Reality Reconnection Score.

    One row per action session. Created on session closure, updated on
    intermediate state transitions. Stores the composite RRS, component
    scores, and confidence.
    """

    __tablename__ = "reality_reconnection_scores"

    __table_args__ = (
        Index("idx_rrs_session", "action_session_id"),
        Index("idx_rrs_user", "user_id", "created_at"),
        {"comment": "Per-session Reality Reconnection Scores"},
    )

    action_session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("action_sessions.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to originating action session",
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to users (denormalized for query efficiency)",
    )

    # --- RRS composite ---
    rrs: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Reality Reconnection Score (0.0-1.0)",
    )
    rrs_confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="RRS confidence (0.0-1.0)",
    )

    # --- Component scores (for debug/audit) ---
    component_scores: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Component scores: activation, reality_contact, abandonment, reflection, trajectory",
    )

    # --- Input metadata ---
    signal_count: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        server_default="0",
        comment="Number of signal categories that contributed to RRS",
    )
    weights_used: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Weight distribution used (may differ from default if RTI adjusted)",
    )

    action_session: Mapped["ActionSession"] = relationship(
        "ActionSession", foreign_keys=[action_session_id]
    )

    def __repr__(self) -> str:
        return (
            f"<RealityReconnectionScore id={self.id} "
            f"rrs={self.rrs:.3f} confidence={self.rrs_confidence:.2f}>"
        )
