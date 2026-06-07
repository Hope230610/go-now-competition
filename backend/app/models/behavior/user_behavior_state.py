"""UserBehaviorState — cross-session behavioral state per user.

Tracks behavioral state, momentum, resistance, and trajectory.
Updated after each feedback submission via BehaviorAggregator.
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class UserBehaviorState(Base):
    """Cross-session behavioral state for a user.

    One row per user. Updated on each feedback submission.
    Read by PipelineAdapter at pipeline start to inject
    behavioral context into CognitiveResolver and Motivation prompts.
    """

    __tablename__ = "user_behavior_state"

    __table_args__ = (
        Index("idx_ubs_user_id", "user_id", unique=True),
        {"comment": "Cross-session behavioral state per user (Phase A: Runtime Causality)"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id"),
        primary_key=True,
        comment="FK to users",
    )

    # Behavioral state
    current_state: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="resistant",
        comment="Behavioral state: frozen/resistant/activated/exploratory/recovering/overloaded",
    )
    momentum: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Momentum direction: -1.0 (regressing) to 1.0 (improving)",
    )
    resistance_level: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.5",
        comment="Action resistance: 0.0 (none) to 1.0 (very resistant)",
    )
    activation_capacity: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.5",
        comment="Capacity to take action: 0.0 (none) to 1.0 (full capacity)",
    )

    # Last seen values (for prompt injection and trajectory)
    last_emotion: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
        comment="Most recent emotion label",
    )
    last_archetype: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Most recent recommended archetype",
    )
    last_intervention: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Most recent intervention type",
    )

    # Behavioral patterns and trajectory
    recent_patterns: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        server_default="[]",
        comment="Extracted behavioral patterns (e.g., prefers_cafe_when_stressed)",
    )
    trajectory: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        server_default="[]",
        comment="Last 10 state snapshots: [{state, timestamp, emotion, outcome}]",
    )

    # Rolling success signal
    success_signal: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Rolling success rate 0.0-1.0 from feedback outcomes",
    )

    # Behavior Control Layer v1 fields
    fatigue_level: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Fatigue level 0.0-1.0 from recent high-intensity/low-satisfaction sessions",
    )
    last_policy: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
        comment="Most recent intervention policy name",
    )
    last_policy_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of last policy decision",
    )

    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        onupdate=func.now(),
        nullable=True,
        comment="Last update timestamp",
    )

    # P3.2: Preference signal fields
    preference_signals: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="Current preference signals snapshot (from PreferenceProfile)",
    )
    recovery_patterns: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="Active recovery patterns (from preference signals)",
    )
    behavioral_rhythm: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="Behavioral rhythm signals (from preference signals)",
    )
    intervention_sensitivity: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.5",
        comment="Intervention sensitivity 0.0-1.0 (from hesitation/overload signals)",
    )

    def __repr__(self) -> str:
        return (
            f"<UserBehaviorState user_id={self.user_id} "
            f"state={self.current_state} momentum={self.momentum}>"
        )
