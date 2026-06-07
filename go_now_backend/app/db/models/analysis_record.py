from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import EmotionLabel, ScenarioType, SocialPreference


class AnalysisRecord(Base):
    """
    分析记录表 —— 系统核心数据表

    每条记录 = 一次完整的「情绪 → 推荐」分析快照。
    保存完整输入与输出，便于：
    - 历史回溯
    - Prompt 调优时的 A/B 对比
    - 个性化推荐的数据基础
    """

    __tablename__ = "analysis_records"

    # ---------- 关联 ----------
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True,
    )
    user: Mapped[User | None] = relationship(back_populates="analysis_records")  # noqa: F821

    # ---------- 用户输入 ----------
    raw_text: Mapped[str] = mapped_column(Text, nullable=False, comment="用户原始输入")
    quick_emotion_tag: Mapped[str | None] = mapped_column(
        String(20), nullable=True, comment="快捷情绪标签（疲劳/无聊/想散心等）",
    )

    # ---------- 情绪分析结果 ----------
    emotion_label: Mapped[EmotionLabel] = mapped_column(
        String(20), nullable=False, comment="一级情绪标签",
    )
    emotion_sub_label: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="二级情绪子类（工作疲惫/社交疲惫）",
    )
    emotion_intensity: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="情绪强度 1-10",
    )
    emotion_underlying_need: Mapped[str] = mapped_column(
        Text, nullable=False, comment="深层心理需求描述",
    )
    emotion_confidence: Mapped[float] = mapped_column(
        Numeric(3, 2), nullable=False, comment="情绪识别置信度 0.00-1.00",
    )

    # ---------- 场景推理结果 ----------
    scenario_type: Mapped[ScenarioType] = mapped_column(
        String(30), nullable=False, comment="场景分类",
    )
    social_preference: Mapped[SocialPreference] = mapped_column(
        String(10), nullable=False, comment="社交偏好",
    )
    environment_preference: Mapped[str] = mapped_column(
        String(30), nullable=False, comment="环境偏好（室内/户外/皆可）",
    )

    # ---------- AI 推荐结果（结构化快照） ----------
    recommendations: Mapped[dict] = mapped_column(
        JSONB, nullable=False, comment="推荐列表 JSON 快照",
    )
    # 示例结构：
    # [
    #   {
    #     "title": "江边散步",
    #     "description": "...",
    #     "reason": "...",
    #     "location_name": "滨江公园",
    #     "activity_type": "放松",
    #     "estimated_time": "1-2小时",
    #     "motivation_message": "..."
    #   }
    # ]

    motivation_message: Mapped[str] = mapped_column(
        Text, nullable=False, comment="行为推动语（独立存储便于分析）",
    )

    # ---------- AI 元数据 ----------
    prompt_version: Mapped[str | None] = mapped_column(
        String(20), nullable=True, comment="使用的 Prompt 版本号",
    )
    model_used: Mapped[str | None] = mapped_column(
        String(30), nullable=True, comment="实际调用的模型标识",
    )
    token_usage: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True, comment="token 用量统计",
    )

    # ---------- 用户反馈（P2 填充） ----------
    feedback_rating: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="整体评分 1-7",
    )
    feedback_comment: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="用户文字反馈",
    )

    __table_args__ = (
        CheckConstraint(
            "emotion_intensity >= 1 AND emotion_intensity <= 10",
            name="ck_intensity_range",
        ),
        CheckConstraint(
            "emotion_confidence >= 0.00 AND emotion_confidence <= 1.00",
            name="ck_confidence_range",
        ),
    )
