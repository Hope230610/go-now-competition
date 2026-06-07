from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    """
    用户表

    支持两种模式：
    - 匿名用户：仅 device_id，无需注册
    - 注册用户：有 uid（未来扩展）
    """

    __tablename__ = "users"

    # ---------- 身份 ----------
    device_id: Mapped[str | None] = mapped_column(
        String(128), unique=True, index=True, nullable=True,
        comment="设备唯一标识（匿名模式）",
    )
    uid: Mapped[str | None] = mapped_column(
        String(64), unique=True, index=True, nullable=True,
        comment="注册用户 ID（P3 扩展）",
    )

    # ---------- 用户偏好（P3 个性化） ----------
    preferred_solo: Mapped[bool] = mapped_column(default=True, comment="偏好独处")
    preferred_social: Mapped[bool] = mapped_column(default=False, comment="偏好社交")
    preferred_outdoor: Mapped[bool] = mapped_column(default=True, comment="偏好户外")

    # ---------- 关联 ----------
    analysis_records: Mapped[list["AnalysisRecord"]] = relationship(  # noqa: F821
        back_populates="user", cascade="all, delete-orphan",
    )

    last_active_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
