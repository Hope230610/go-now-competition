"""ActionOutcomeRecord — per-action-session behavioral outcome tracking.

Tracks completion level, emotional delta, and intervention metrics for each
action session. Used by the outcome evaluation engine and reality calibrator.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins.id_mixin import IDMixin
from app.models.mixins.timestamp_mixin import TimestampMixin


class ActionOutcomeRecord(Base, IDMixin, TimestampMixin):
    """Behavioral outcome evaluation per action session.

    One row per action session that reached a terminal or near-terminal state.
    Tracks what actually happened after the recommendation was delivered.
    """

    __tablename__ = "action_outcome_records"

    __table_args__ = (
        Index("idx_action_outcome_user", "user_id", "evaluation_time"),
        Index("idx_action_outcome_session", "action_session_id"),
        {"comment": "Behavioral outcome evaluation records per action session"},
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
    completion_level: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        server_default="0",
        comment="0=no_action, 1=departed, 2=arrived, 3=reflected",
    )
    reflection_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Self-report score from reflection (nullable if no reflection)",
    )
    emotion_delta: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Valence change from recommendation time to follow-up session",
    )
    intervention_count: Mapped[int] = mapped_column(
        nullable=False,
        server_default="0",
        comment="Total interventions delivered during this action session",
    )
    reentry_count: Mapped[int] = mapped_column(
        nullable=False,
        server_default="0",
        comment="Number of re-entry events for this session",
    )
    evaluation_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        comment="When this evaluation was created",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="1.0",
        comment="Evaluation confidence (1.0=high, 0.0=skip)",
    )
    behavioral_level: Mapped[int | None] = mapped_column(
        SmallInteger,
        nullable=True,
        comment="Behavioral recovery level 0-5 (NULL for legacy rows)",
    )
    metadata_: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Flexible evaluation metadata",
    )

    action_session: Mapped["ActionSession"] = relationship(
        "ActionSession", foreign_keys=[action_session_id]
    )

    def __repr__(self) -> str:
        return (
            f"<ActionOutcomeRecord id={self.id} "
            f"level={self.completion_level} delta={self.emotion_delta}>"
        )