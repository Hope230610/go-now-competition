from __future__ import annotations

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserFeedback(Base):
    """
    用户反馈表（P2）

    记录用户对单条推荐的评价，用于：
    - 推荐质量监控
    - Prompt 调优依据
    - 个性化模型训练数据
    """

    __tablename__ = "user_feedback"

    analysis_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_records.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    place_id: Mapped[int | None] = mapped_column(
        ForeignKey("places.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )

    # ---------- 评价内容 ----------
    rating: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="评分 1=不喜欢 3=一般 5=喜欢 7=非常喜欢",
    )
    comment: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="文字反馈",
    )
    # 未来可扩展：did_go (是否真的去了), went_with (和谁去的)

    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 7", name="ck_feedback_rating"),
    )
