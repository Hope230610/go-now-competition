"""PseudoRealitySignal — raw signal vectors for reality reconnection inference.

Stores derived behavioral signals per action session, computed from
app-only data sources. Six signal categories: activation, abandonment,
reality_contact, hesitation, reflection, trajectory.

Governance: anti-surveillance constraint — no GPS, location, or movement
data is ever stored in this model. All signals derive from UserBehaviorEvent
records, ActionSession state/timestamps, and ActionOutcomeRecord data.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins.id_mixin import IDMixin
from app.models.mixins.timestamp_mixin import TimestampMixin


class PseudoRealitySignal(Base, IDMixin, TimestampMixin):
    """Pseudo-reality signal vector per action session.

    One row per action session. Updated at session lifecycle boundaries:
    creation, state transition, and closure. Signal categories are JSONB
    dicts containing individual signal values and their confidence levels.
    """

    __tablename__ = "pseudo_reality_signals"

    __table_args__ = (
        Index("idx_pseudo_reality_signals_session", "action_session_id"),
        Index("idx_pseudo_reality_signals_user", "user_id", "created_at"),
        {"comment": "Pseudo-reality signal vectors for behavioral recovery inference"},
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

    # --- Six signal categories (JSONB: {value: float, confidence: float, signals: {...}}) ---
    activation_signals: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Action initiation signals: navigation_start, place_selection_intent, session_commitment_duration",
    )
    abandonment_signals: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Behavioral interruption signals: route_exit, navigation_cancel, app_kill, no_follow_through",
    )
    reality_contact_signals: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Reality contact proxy: app_background_duration, return_latency, session_continuation",
    )
    hesitation_signals: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Hesitation structure: repeated_selection, dismiss_pattern, click_variance, short_loops",
    )
    reflection_signals: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Reflection quality: sentiment, emotional_delta, narrative_coherence",
    )
    trajectory_signals: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Behavioral trajectory: chain_pattern, revisit_frequency, activation_cycles, recovery_latency",
    )

    # --- Composite scores ---
    activation_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Aggregated activation score (0.0-1.0)",
    )
    abandonment_penalty: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Aggregated abandonment penalty (0.0-1.0)",
    )
    reality_contact_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Aggregated reality contact proxy (0.0-1.0)",
    )
    hesitation_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Aggregated hesitation structure score (0.0-1.0)",
    )
    reflection_stability: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Aggregated reflection stability score (0.0-1.0)",
    )
    trajectory_improvement: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Aggregated trajectory improvement score (0.0-1.0)",
    )

    # --- Confidence ---
    signal_confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Overall signal vector confidence (0.0-1.0)",
    )
    is_degraded: Mapped[bool] = mapped_column(
        nullable=False,
        server_default="false",
        comment="True if signal computation failed and defaults were used",
    )

    # --- Collection context ---
    collection_trigger: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
        comment="Trigger point: creation, transition, closure",
    )

    action_session: Mapped["ActionSession"] = relationship(
        "ActionSession", foreign_keys=[action_session_id]
    )

    def __repr__(self) -> str:
        return (
            f"<PseudoRealitySignal id={self.id} "
            f"session={self.action_session_id} "
            f"confidence={self.signal_confidence:.2f}>"
        )
