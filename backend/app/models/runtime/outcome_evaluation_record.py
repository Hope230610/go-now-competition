"""OutcomeEvaluationRecord — behavioral outcome evaluation.

Tracks whether recommendations actually helped the user emotionally,
evaluated at delayed windows (24h, 7d). Uses emotion-based scoring,
not click/engagement metrics.

Governance: evaluations are "associated with" recommendations,
not "caused by" them. No causal claims. Per-user isolation.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class OutcomeEvaluationRecord(Base):
    """Per-recommendation outcome evaluation record.

    One row per evaluation attempt per recommendation.
    Created by outcome_learning service at 24h and 7d windows.
    """

    __tablename__ = "outcome_evaluation_records"

    __table_args__ = (
        Index("idx_oer_user_id", "user_id"),
        Index("idx_oer_recommendation_id", "recommendation_id"),
        Index("idx_oer_evaluation_time", "evaluation_time"),
        {"comment": "Behavioral outcome evaluation records — P3.3"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    recommendation_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recommendation_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    evaluation_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    emotion_delta: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Valence change from recommendation time to evaluation time",
    )
    behavioral_completion: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
        comment="Did the user visit the recommended place within 48h",
    )
    stabilization_signal: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Stability of emotional state at evaluation time",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Evaluation confidence based on follow-up session timing",
    )
    evaluation_window: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="Evaluation window: 24h | 7d",
    )
    attribution_record_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("attribution_records.id", ondelete="SET NULL"),
        nullable=True,
        comment="FK to attribution record (Behavioral Experiment Runtime v1)",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<OutcomeEvaluation rec_id={self.recommendation_id} "
            f"delta={self.emotion_delta} conf={self.confidence:.2f}>"
        )
