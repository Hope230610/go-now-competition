"""DimensionVariant — variant definition for a behavioral experiment dimension."""

from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class DimensionVariant(Base, IDMixin, ImmutableMixin):
    """Defines a single variant within an experiment's intervention dimension.

    Each variant specifies parameter_overrides that map to InterventionProfile fields.
    Exactly one variant per experiment MUST be marked is_control.
    Variants are immutable after creation — no modification within an experiment.
    """

    __tablename__ = "dimension_variants"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_dimension_variants_public_id"),
        Index("idx_dimension_variants_experiment", "experiment_definition_id"),
        {"comment": "Dimension variant definitions for behavioral experiments"},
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
        comment="Variant identifier (e.g. 'high_empathy', 'control')",
    )
    variant_value: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Dimension-specific value (e.g. 'high', 'low', 'control')",
    )
    parameter_overrides: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Intervention dial parameter overrides (empathy_weight, info_density, etc.)",
    )
    is_control: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
        comment="Whether this is the control variant",
    )
    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        comment="Human-readable description of what this variant tests",
    )

    def __repr__(self) -> str:
        return (
            f"<DimensionVariant id={self.id} "
            f"variant_name={self.variant_name!r} "
            f"is_control={self.is_control}>"
        )
