"""ActionSession — MBAL action lifecycle session.

Tracks the real-world action lifecycle from navigation opening through
arrival and optional reflection. Linked to an EmotionSession for context.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, String, func, Enum as SAEnum, text as sa_text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin

# Python-side enum for action states
import enum


class ActionState(str, enum.Enum):
    NAVIGATING = "NAVIGATING"
    DEPARTED = "DEPARTED"
    ARRIVED = "ARRIVED"
    ABANDONED = "ABANDONED"
    REFLECTED = "REFLECTED"


# Valid state transitions
ACTION_STATE_TRANSITIONS: dict[ActionState, set[ActionState]] = {
    ActionState.NAVIGATING: {ActionState.DEPARTED, ActionState.ABANDONED},
    ActionState.DEPARTED: {ActionState.ARRIVED, ActionState.ABANDONED},
    ActionState.ARRIVED: {ActionState.REFLECTED, ActionState.ABANDONED},
    ActionState.ABANDONED: set(),  # terminal
    ActionState.REFLECTED: set(),  # terminal
}


class ActionSession(Base, IDMixin, TimestampMixin):
    """MBAL action lifecycle session.

    One row per action attempt. Tracks navigation through arrival/reflection.
    """

    __tablename__ = "action_sessions"

    __table_args__ = (
        Index("idx_action_sessions_user", "user_id"),
        Index("idx_action_sessions_emotion_session", "emotion_session_id"),
        Index("idx_action_sessions_state", "action_state"),
        Index("idx_action_sessions_created", "created_at"),
        {"comment": "MBAL action lifecycle sessions"},
    )

    emotion_session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to originating emotion session",
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to users",
    )
    place_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("places.id", ondelete="SET NULL"),
        nullable=True,
        comment="FK to destination place",
    )
    place_name: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
        comment="Destination place name snapshot",
    )
    latitude: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Destination latitude",
    )
    longitude: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Destination longitude",
    )
    action_state: Mapped[str] = mapped_column(
        SAEnum(
            "NAVIGATING", "DEPARTED", "ARRIVED", "ABANDONED", "REFLECTED",
            name="action_state_enum",
            create_type=False,
        ),
        nullable=False,
        server_default="NAVIGATING",
        comment="Current action lifecycle state",
    )
    navigation_opened_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When map navigation was opened",
    )
    departure_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When user confirmed departure",
    )
    arrival_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When user confirmed arrival",
    )
    abandoned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When action was abandoned (auto or manual)",
    )
    reflected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When user submitted reflection",
    )
    reconnect_required: Mapped[bool] = mapped_column(
        default=True,
        server_default=sa_text("true"),
        comment="Whether this session needs re-entry prompting",
    )
    last_active_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Last time user interacted with this action session",
    )
    pending_intervention: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Pending intervention type set by scheduler",
    )
    resume_priority: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Re-entry priority score (0.0-1.0)",
    )
    metadata_: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="Flexible action metadata (reflection text, etc.)",
    )

    def can_transition_to(self, target: ActionState) -> bool:
        """Check if a state transition is valid."""
        current = ActionState(self.action_state)
        return target in ACTION_STATE_TRANSITIONS.get(current, set())

    def __repr__(self) -> str:
        return (
            f"<ActionSession id={self.id} "
            f"state={self.action_state} place={self.place_name}>"
        )
