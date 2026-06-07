"""UserBehaviorEvent — atomic per-action behavior event logging.

Captures individual user actions (visit, save, unsave, click-through, dwell, dismiss)
with device identity and timestamps. Complements UserBehaviorState (aggregate) with
per-event granularity for P2 behavior tracking.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class UserBehaviorEvent(Base, IDMixin, TimestampMixin):
    """Atomic user behavior event for P2 behavior tracking.

    One row per action. Non-blocking writes (202 Accepted).
    Queried by user_id for behavior pattern analysis.
    """

    __tablename__ = "user_behavior_events"

    __table_args__ = (
        Index("idx_ube_user_event", "user_id", "event_type"),
        Index("idx_ube_user_place", "user_id", "place_id"),
        Index("idx_ube_created_at", "created_at"),
        {"comment": "Atomic user behavior events — P2 behavior tracking"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to users",
    )
    session_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="SET NULL"),
        nullable=True,
        comment="FK to emotion_sessions (nullable for cross-session events)",
    )
    event_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="Event type: visit/save/unsave/click_through/dwell/dismiss",
    )
    place_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("places.id", ondelete="SET NULL"),
        nullable=True,
        comment="FK to places (nullable for non-place events)",
    )
    device_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Device identity string for cross-device attribution",
    )
    event_data: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="Flexible event metadata (e.g., dwell_seconds, source)",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="Server-side event timestamp",
    )

    def __repr__(self) -> str:
        return (
            f"<UserBehaviorEvent user_id={self.user_id} "
            f"type={self.event_type} place_id={self.place_id}>"
        )
