"""Scoring weight configuration for the unified Emotion Space Scorer."""

from __future__ import annotations

from sqlalchemy import Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import TimestampMixin


class ScoringWeightConfig(Base, TimestampMixin):
    """Configurable scoring dimension weight with governance bounds."""

    __tablename__ = "scoring_weight_config"

    dimension: Mapped[str] = mapped_column(
        String(30), primary_key=True,
        comment="Scoring dimension (e.g. affinity, need_match, atmosphere_fit)",
    )
    weight: Mapped[float] = mapped_column(
        Float, nullable=False,
        comment="Weight value between min_bound and max_bound",
    )
    min_bound: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.05,
        comment="Minimum allowed weight",
    )
    max_bound: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.40,
        comment="Maximum allowed weight",
    )
    updated_by: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        comment="Who last updated this config",
    )

    def __repr__(self) -> str:
        return f"<ScoringWeightConfig {self.dimension}={self.weight}>"
