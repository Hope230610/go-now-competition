"""Identity — abstract identity anchor for runtime continuity.

One Identity can bind multiple DeviceIdentities.
One Identity maps to one User (persistence anchor).
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class Identity(Base, IDMixin, TimestampMixin):
    """Abstract identity — the long-term continuity anchor.

    Identity is NOT authentication. It is:
    - A persistent identifier that survives across sessions
    - A mount point for RuntimeSession, RecoveryCycle (future)
    - An abstraction that enables multiple identity types (device, wechat, apple)

    Phase 1: identity_type is always "anonymous" (device-bound).
    """

    __tablename__ = "identities"

    __table_args__ = (
        Index("idx_identities_user_id", "user_id"),
        {"comment": "Abstract identity anchors — runtime continuity layer"},
    )

    identity_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="anonymous",
        comment="Identity type: anonymous | wechat | apple | email",
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to users — persistence anchor",
    )
    state: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="active",
        comment="Identity state: active | dormant | returning | fragmented",
    )

    # -- Relationships --
    user: Mapped["User"] = relationship("User", back_populates="identities", lazy="selectin")
    device_identities: Mapped[list["DeviceIdentity"]] = relationship(
        "DeviceIdentity", back_populates="identity", lazy="selectin"
    )
    runtime_sessions: Mapped[list["RuntimeSession"]] = relationship(
        "RuntimeSession", back_populates="identity", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<Identity id={self.id} type={self.identity_type!r} user_id={self.user_id}>"
