"""GovernanceLearningState — adaptive learning pause state.

Tracks whether adaptive scoring is enabled per user per intervention family.
When the AdaptiveLearningPauseGate detects consecutive dangerous patterns,
it pauses adaptive learning for the affected family.

Governance: persisted across sessions. Recovery requires
24h cooldown + manual governance clear.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class GovernanceLearningState(Base):
    """Per-user per-intervention-family adaptive learning state.

    Composite PK on (user_id, intervention_family).
    One row per active or paused learning family.
    """

    __tablename__ = "governance_learning_state"

    __table_args__ = (
        {"comment": "Governance adaptive learning state — P3-C"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    intervention_family: Mapped[str] = mapped_column(
        String(30),
        primary_key=True,
        comment="Policy family: empathy | activation | exploration | reinforcement | density",
    )
    adaptive_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
        comment="Whether adaptive learning is active for this family",
    )
    pause_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Reason for pause (e.g., consecutive negative rewards)",
    )
    paused_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the pause was triggered",
    )
    consecutive_negative_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
        comment="Current consecutive negative reward count",
    )
    last_reward_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Most recent reward score for this family",
    )
    last_evaluated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the last reward was evaluated",
    )

    def __repr__(self) -> str:
        return (
            f"<GovernanceLearningState user={self.user_id} "
            f"family={self.intervention_family} "
            f"enabled={self.adaptive_enabled}>"
        )
