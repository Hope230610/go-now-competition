"""ExperimentConfig entity — A/B experiment definition."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class ExperimentConfig(Base, IDMixin, ImmutableMixin):
    """ExperimentConfig — defines a controlled A/B experiment.

    Stores experiment metadata, variant definitions, and participation thresholds.
    Variants are stored as a JSONB array for flexibility:
    [{"name": "Control", "description": "..."}, {"name": "ToneShift", "description": "..."}]
    """

    __tablename__ = "experiment_configs"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_experiment_configs_public_id"),
        UniqueConstraint("experiment_id", name="uq_experiment_configs_experiment_id"),
        Index("idx_experiment_configs_active", "is_active"),
        {"comment": "A/B experiment configuration and variant definitions"},
    )

    experiment_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Unique experiment identifier (e.g. exp_tone_shift_001)",
    )
    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        comment="Human-readable experiment name",
    )
    hypothesis: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="What this experiment aims to validate",
    )
    start_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Experiment start date",
    )
    end_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Experiment end date",
    )
    variants: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Variant definitions: [{name, description}]",
    )
    min_sample_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="20",
        comment="Minimum users per variant for statistical validity",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
        comment="Whether this experiment is currently running",
    )

    def __repr__(self) -> str:
        return (
            f"<ExperimentConfig id={self.id} "
            f"experiment_id={self.experiment_id!r} "
            f"active={self.is_active}>"
        )
