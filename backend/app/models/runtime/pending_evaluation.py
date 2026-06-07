"""PendingEvaluation — tracks recommendations awaiting delayed outcome evaluation.

Created at recommendation persistence time. The delayed evaluation worker
scans for records where the evaluation window has elapsed and processes them.

Status flow: pending → completed | skipped
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PendingEvaluation(Base):
    """One row per recommendation awaiting outcome evaluation."""

    __tablename__ = "pending_evaluations"

    __table_args__ = (
        Index("idx_pe_user_status", "user_id", "status"),
        Index("idx_pe_created_at", "created_at"),
        {"comment": "Pending outcome evaluations — created at recommendation time"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    recommendation_item_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recommendation_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    valence_at_recommendation: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="User's emotion valence at recommendation time [-1.0, 1.0]",
    )
    evaluation_window: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="Evaluation window: 24h | 7d",
    )
    status: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        server_default="pending",
        comment="pending | completed | skipped",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<PendingEvaluation item_id={self.recommendation_item_id} "
            f"window={self.evaluation_window} status={self.status}>"
        )
