"""City — geographic scope for place data and recommendations.

Each city defines a center point and default search radius,
enabling multi-city POI isolation and regional recommendation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Float, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.discovery.place import Place


class City(Base, IDMixin, TimestampMixin):
    """City configuration for multi-city support.

    Stores city metadata including center coordinates and default search radius.
    Used to scope POI queries and provide geographic context.
    """

    __tablename__ = "cities"

    __table_args__ = (
        {"comment": "City configuration for multi-city POI support"},
    )

    name: Mapped[str] = mapped_column(
        String(30), nullable=False, unique=True, comment="City name (Chinese)"
    )
    name_en: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="City name (English)"
    )
    center_lat: Mapped[float] = mapped_column(
        Float, nullable=False, comment="City center latitude"
    )
    center_lng: Mapped[float] = mapped_column(
        Float, nullable=False, comment="City center longitude"
    )
    default_radius_km: Mapped[float] = mapped_column(
        Float, nullable=False, default=5.0,
        comment="Default search radius in km",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True,
        comment="Whether this city is active for queries",
    )

    # Relationships
    places: Mapped[list["Place"]] = relationship(back_populates="city_config")

    def __repr__(self) -> str:
        return f"<City {self.name} ({self.name_en})>"
