from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.enums import ActionType


class UserBehavior(Base):
    """
    用户行为表（P3）

    记录用户在推荐结果页的具体行为，
    用于个性化推荐模型训练和产品数据分析。
    """

    __tablename__ = "user_behaviors"

    analysis_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_records.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )

    action: Mapped[ActionType] = mapped_column(
        String(20), nullable=False, comment="行为类型",
    )
    target_index: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="点击的推荐项序号（从 0 开始）",
    )
    meta: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="扩展数据，如 {\"share_platform\": \"wechat\"}",
    )
