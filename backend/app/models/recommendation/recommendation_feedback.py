"""RecommendationFeedback — per-item explicit and implicit feedback.

Tracks user reactions to individual recommendation items (like/dislike/skip,
click-through, dwell time). Feeds into ScoringService via FeedbackAggregator
for history_boost computation in P2.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class RecommendationFeedback(Base, IDMixin, TimestampMixin):
    """Per-item recommendation feedback for P2 scoring enrichment.

    One row per feedback signal. Multiple feedbacks allowed per item per user.
    Explicit signals (like/dislike/skip) weighted at 1.0x.
    Implicit signals (click_through, dwell) weighted at 0.3x.
    """

    __tablename__ = "recommendation_feedback"

    __table_args__ = (
        Index("idx_rf_user_item", "user_id", "recommendation_item_id"),
        Index("idx_rf_item_type", "recommendation_item_id", "feedback_type"),
        Index("idx_rf_created_at", "created_at"),
        {"comment": "Per-item recommendation feedback — P2 scoring enrichment"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to users",
    )
    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to emotion_sessions",
    )
    recommendation_item_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recommendation_items.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to recommendation_items",
    )
    feedback_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Feedback type: explicit or implicit",
    )
    feedback_action: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="Action: like/dislike/skip/click_through/dwell",
    )
    feedback_value: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Normalized value 0.0-1.0",
    )
    dwell_seconds: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Dwell time in seconds (nullable for non-dwell events)",
    )
    metadata_: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="Flexible metadata (e.g., is_duplicate flag, device info)",
    )
    scene_id: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Scene identifier from recommendation reasoning (Reality Layer V1)",
    )
    reasoning_chain: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="Reasoning chain from recommendation (Reality Layer V1)",
    )
    selection_context: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="Top-K selection context: selected_rank, total_options, unselected_item_ids",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="Server-side feedback timestamp",
    )

    def __repr__(self) -> str:
        return (
            f"<RecommendationFeedback item_id={self.recommendation_item_id} "
            f"action={self.feedback_action} value={self.feedback_value}>"
        )
