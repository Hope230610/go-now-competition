"""RuntimeSession — short-term behavioral consciousness layer.

One RuntimeSession represents a continuous usage period.
Auto-created on first request, auto-closed after 60min idle.
"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class RuntimeSession(Base, IDMixin, TimestampMixin):
    """Runtime session — short-term behavioral context container.

    Represents a continuous usage period for an identity.
    Not a login session — it is a behavioral continuity marker.

    Lifecycle:
    - Created on first request when no active session exists
    - Extended on subsequent requests (last_active_at updated)
    - Auto-closed after 60 minutes of inactivity
    """

    __tablename__ = "runtime_sessions"

    __table_args__ = (
        Index("idx_runtime_sessions_identity_id", "identity_id"),
        Index("idx_runtime_sessions_active", "identity_id", "is_active"),
        {"comment": "Runtime sessions — short-term behavioral consciousness"},
    )

    identity_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("identities.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to identities",
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="Session start time",
    )
    last_active_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="Last activity timestamp",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
        comment="Whether session is currently active",
    )
    emotion_sessions_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
        comment="Number of EmotionSessions in this runtime session",
    )

    # -- Relationships --
    identity: Mapped["Identity"] = relationship(
        "Identity", back_populates="runtime_sessions", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<RuntimeSession id={self.id} identity_id={self.identity_id} active={self.is_active}>"
