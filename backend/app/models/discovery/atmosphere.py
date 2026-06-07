"""Atmosphere — first-class emotional atmosphere entity for the Emotion Space Map."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Float, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.discovery.place import Place


class Atmosphere(Base, IDMixin, TimestampMixin):
    """Atmosphere — emotional atmosphere archetype.

    First-class entity in the Emotion Space Map. Each atmosphere defines
    an emotional quality a space can provide, bridging places to emotions
    through the atmosphere layer.
    """

    __tablename__ = "atmospheres"

    __table_args__ = (
        UniqueConstraint("atmosphere_id", name="uq_atmospheres_atmosphere_id"),
        Index("idx_atmospheres_group", "group"),
        {"comment": "Emotional atmosphere archetypes for the Emotion Space Map"},
    )

    atmosphere_id: Mapped[str] = mapped_column(
        String(50), nullable=False, unique=True,
        comment="Unique atmosphere identifier (e.g. warm_cozy, open_freedom)",
    )
    group: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True,
        comment="Atmosphere group: safety/release/exploration/connection/observation",
    )
    name_zh: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="Chinese display name",
    )
    name_en: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="English display name",
    )
    valence_affinity: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0,
        comment="Emotional valence this atmosphere tends to produce [-1.0, 1.0]",
    )
    arousal_range: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment='{"min": float, "max": float}',
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        comment="Atmosphere description for documentation",
    )

    # Relationships
    places: Mapped[list["Place"]] = relationship(
        back_populates="atmosphere",
        foreign_keys="Place.atmosphere_id",
        primaryjoin="Atmosphere.atmosphere_id == Place.atmosphere_id",
    )

    def __repr__(self) -> str:
        return f"<Atmosphere {self.atmosphere_id} {self.name_zh!r}>"
