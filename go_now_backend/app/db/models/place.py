from __future__ import annotations

from sqlalchemy import (
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Place(Base):
    """
    地点表（P2）

    存储城市内的具体地点信息，
    每个地点可关联多个情绪标签，用于「情绪 → 地点」匹配。
    """

    __tablename__ = "places"

    name: Mapped[str] = mapped_column(String(100), nullable=False, comment="地点名称")
    address: Mapped[str | None] = mapped_column(Text, nullable=True, comment="详细地址")
    city: Mapped[str] = mapped_column(String(30), nullable=False, index=True, comment="所在城市")
    district: Mapped[str | None] = mapped_column(String(30), nullable=True, comment="区域")

    # ---------- 地理位置 ----------
    latitude: Mapped[float] = mapped_column(Float, nullable=False, comment="纬度")
    longitude: Mapped[float] = mapped_column(Float, nullable=False, comment="经度")

    # ---------- 基础分类 ----------
    place_type: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True,
        comment="地点类型（咖啡馆/公园/书店/商场等）",
    )
    avg_stay_minutes: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="平均停留时长（分钟）",
    )

    # ---------- 可用时段 / 元数据 ----------
    open_hours: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="营业时间 JSON，如 {\"mon\": \"09:00-22:00\"}",
    )
    tags: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="自由标签，如 [\"安静\", \"有插座\", \"适合办公\"]",
    )

    # ---------- 数据来源 ----------
    source: Mapped[str | None] = mapped_column(
        String(30), nullable=True, comment="数据来源（manual/google/amap）",
    )

    # ---------- 关联 ----------
    emotions: Mapped[list[PlaceEmotion]] = relationship(
        back_populates="place", cascade="all, delete-orphan",
    )


class PlaceEmotion(Base):
    """
    地点-情绪关联表（P2）

    一个地点可以对应多种情绪场景，每种场景有权重（适配度）。
    查询时按 emotion_label + scenario_type 匹配，取权重最高的地点。
    """

    __tablename__ = "place_emotions"

    place_id: Mapped[int] = mapped_column(
        ForeignKey("places.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    place: Mapped[Place] = relationship(back_populates="emotions")

    emotion_label: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True, comment="匹配的一级情绪标签",
    )
    scenario_type: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True, comment="匹配的场景类型",
    )
    weight: Mapped[float] = mapped_column(
        Numeric(3, 2), nullable=False, comment="适配度权重 0.00-1.00",
    )
    reason: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="匹配理由（运营/人工标注）",
    )
