"""RuntimeMetricRecord — aggregated runtime degradation metrics per user.

Stores computed metrics (diversity_entropy, recommendation_loop_rate, etc.)
for observability and health scoring. Written by RuntimeObservatoryService.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class RuntimeMetricRecord(Base, IDMixin, TimestampMixin):
    """Aggregated runtime metric for a user over a time window.

    One row per metric per computation cycle.
    Queried by RuntimeObservatoryService for health scoring.
    """

    __tablename__ = "runtime_metrics"

    __table_args__ = (
        Index("idx_rm_user_metric", "user_id", "metric_name"),
        Index("idx_rm_computed_at", "computed_at"),
        {"comment": "Aggregated runtime degradation metrics — P3.1 observability"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        comment="FK to users",
    )
    metric_name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Metric name: diversity_entropy|novelty_acceptance_rate|recommendation_loop_rate|activation_success_rate|emotional_recurrence_rate|fatigue_cascade_score|intervention_decay_rate",
    )
    metric_value: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Computed metric value (0.0-1.0 normalized)",
    )
    window_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Start of the aggregation window",
    )
    window_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="End of the aggregation window",
    )
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="When this metric was computed",
    )

    def __repr__(self) -> str:
        return (
            f"<RuntimeMetric user_id={self.user_id} "
            f"metric={self.metric_name} value={self.metric_value}>"
        )
