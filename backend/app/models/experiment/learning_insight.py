"""LearningInsight — behavioral learning insight from experiment attribution analysis."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class LearningInsight(Base, IDMixin, TimestampMixin):
    """Generated insight from behavioral experiment attribution analysis.

    Each insight represents a finding about which intervention strategy works best
    for which emotional-behavioral state. Insights enter a governance review queue
    and are only applied after human approval.

    review_status gates all downstream usage: pending_review → approved/rejected → archived.
    """

    __tablename__ = "learning_insights"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_learning_insights_public_id"),
        Index("idx_learning_insights_experiment", "experiment_definition_id"),
        Index("idx_learning_insights_review_status", "review_status"),
        {"comment": "Behavioral learning insights — governance-reviewed experiment findings"},
    )

    experiment_definition_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("experiment_definitions.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to experiment definition",
    )
    insight_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="Insight type: variant_winner/state_interaction/no_signal/insufficient_data",
    )
    dimension: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Intervention dimension",
    )
    findings: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Structured findings: effect_size, confidence_interval, state_segments",
    )
    confidence_level: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="Overall confidence: high/medium/low",
    )
    sample_sizes: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Per-variant, per-state N counts",
    )
    report_markdown: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Full human-readable learning report in markdown",
    )
    review_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="pending_review",
        comment="Governance review status: pending_review/approved/rejected/archived",
    )
    review_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Reason for approval/rejection by governance reviewer",
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of governance review",
    )

    def __repr__(self) -> str:
        return (
            f"<LearningInsight id={self.id} "
            f"type={self.insight_type!r} "
            f"dimension={self.dimension!r} "
            f"review={self.review_status!r}>"
        )
