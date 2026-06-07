"""AttributionRecord — links an exposure to an outcome evaluation for behavioral attribution."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class AttributionRecord(Base, IDMixin, ImmutableMixin):
    """Links an exposure record to an outcome evaluation record.

    Forms the critical causal chain: session → exposure → recommendation → outcome → attribution.
    One exposure can produce multiple attributions (24h and 7d windows).
    Confidence < 0.3 is flagged as low_confidence but never excluded from analysis.
    """

    __tablename__ = "attribution_records"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_attribution_records_public_id"),
        Index("idx_attribution_records_experiment", "experiment_definition_id"),
        Index("idx_attribution_records_exposure", "exposure_record_id"),
        Index("idx_attribution_records_outcome", "outcome_evaluation_record_id"),
        Index("idx_attribution_records_variant", "variant_name"),
        {"comment": "Attribution records — behavioral experiment outcome attribution"},
    )

    exposure_record_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("exposure_records.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to the exposure record",
    )
    outcome_evaluation_record_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("outcome_evaluation_records.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to the outcome evaluation record",
    )
    experiment_definition_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("experiment_definitions.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to experiment definition",
    )
    variant_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Variant name at time of exposure",
    )
    dimension: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Intervention dimension",
    )
    evaluation_window: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="Evaluation window: 24h or 7d",
    )
    attribution_confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Confidence score (0-1) based on data quality",
    )
    is_low_confidence: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
        comment="True if attribution_confidence < 0.3",
    )

    def __repr__(self) -> str:
        return (
            f"<AttributionRecord id={self.id} "
            f"variant={self.variant_name!r} "
            f"window={self.evaluation_window!r} "
            f"conf={self.attribution_confidence:.2f}>"
        )
