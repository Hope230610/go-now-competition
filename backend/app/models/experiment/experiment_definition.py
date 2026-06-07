"""ExperimentDefinition — behavioral experiment definition with dimension taxonomy."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class ExperimentDefinition(Base, IDMixin, TimestampMixin):
    """Defines a controlled behavioral experiment operating on a single intervention dimension.

    Each experiment targets exactly one dimension from the InterventionDimension taxonomy.
    At most one experiment per dimension may be active at a time.
    Lifecycle: draft → active → paused/completed → archived.
    """

    __tablename__ = "experiment_definitions"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_experiment_definitions_public_id"),
        UniqueConstraint("experiment_id", name="uq_experiment_definitions_experiment_id"),
        Index("idx_experiment_definitions_active", "status"),
        Index("idx_experiment_definitions_dimension", "dimension"),
        {"comment": "Behavioral experiment definitions — v1 single-dimension experiments"},
    )

    experiment_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Unique experiment identifier (e.g. exp_empathy_001)",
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
    dimension: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Intervention dimension (e.g. EMPATHY_INTENSITY, INFO_DENSITY)",
    )
    start_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Experiment planned start date",
    )
    end_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Experiment planned end date",
    )
    min_sample_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="30",
        comment="Minimum users per variant for statistical validity",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="draft",
        comment="Lifecycle status: draft/active/paused/completed/archived",
    )
    created_by: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Operator who created the experiment",
    )

    def __repr__(self) -> str:
        return (
            f"<ExperimentDefinition id={self.id} "
            f"experiment_id={self.experiment_id!r} "
            f"dimension={self.dimension!r} "
            f"status={self.status!r}>"
        )
