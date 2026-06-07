"""User entity — system主体，所有行为和情绪数据的锚点."""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Index, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, SoftDeleteMixin, TimestampMixin


class User(Base, IDMixin, TimestampMixin, SoftDeleteMixin):
    """User entity.

    System主体。每个用户关联多条 EmotionSession，
    长期积累 PersonalizationProfile（P3 阶段实现）。

    Soft delete allowed: 支持 GDPR 数据删除请求，
    同时保留聚合统计数据。
    """

    __tablename__ = "users"

    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        UniqueConstraint("public_id", name="uq_users_public_id"),
        Index("idx_users_phone", "phone"),
        Index(
            "idx_users_active_email",
            "email",
            postgresql_where="deleted_at IS NULL",
        ),
        Index(
            "idx_users_active",
            "id",
            postgresql_where="deleted_at IS NULL",
        ),
        {"comment": "System users — the anchor entity for all data"},
    )

    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="User email (nullable for third-party auth users)",
    )
    phone: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="User phone number",
    )
    nickname: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="User display name",
    )
    avatar_url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Avatar URL",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
        comment="Account active status",
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Last login timestamp",
    )

    # --- Relationships ---

    emotion_sessions: Mapped[list["EmotionSession"]] = relationship(
        "EmotionSession",
        back_populates="user",
        lazy="selectin",
        cascade="save-update, merge",
    )

    identities: Mapped[list["Identity"]] = relationship(
        "Identity",
        back_populates="user",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} nickname={self.nickname!r}>"
