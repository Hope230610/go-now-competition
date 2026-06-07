"""UserCollection — user bookmarked places for emotion-aware recall."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.user.user import User
    from app.models.discovery.place import Place


class UserCollection(Base, IDMixin, TimestampMixin):
    """User-collected (bookmarked) places.

    Allows users to save POIs they're interested in without
    requiring GPS check-in. Signals engagement for behavior state transitions.
    """

    __tablename__ = "user_collections"

    __table_args__ = (
        Index(
            "uq_user_collections_active_user_place",
            "user_id",
            "place_id",
            unique=True,
            postgresql_where="soft_deleted_at IS NULL",
        ),
        Index("idx_user_collections_user_id", "user_id"),
        {"comment": "User-collected places — lightweight bookmarks"},
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to users",
    )
    place_id: Mapped[int] = mapped_column(
        ForeignKey("places.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to places",
    )
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("emotion_sessions.id", ondelete="SET NULL"),
        nullable=True,
        comment="Session in which this collection was made",
    )
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="When the user collected this place",
    )
    soft_deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Soft delete timestamp; NULL means active",
    )

    # Relationships
    user: Mapped["User"] = relationship("User", lazy="selectin")
    place: Mapped["Place"] = relationship("Place", lazy="selectin")

    def __repr__(self) -> str:
        return f"<UserCollection user_id={self.user_id} place_id={self.place_id}>"
