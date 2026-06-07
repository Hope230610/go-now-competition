"""Place and PlaceEmotion — real-world location data for emotion-aware recommendations.

Each Place can be associated with multiple emotion scenarios via PlaceEmotion,
enabling deterministic emotion-to-location matching.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.models.discovery.atmosphere import Atmosphere
    from app.models.discovery.city import City


class Place(Base, IDMixin, TimestampMixin):
    """Real-world place with emotion-aware tagging.

    Stores specific locations with coordinates, type, and metadata
    for matching against user emotion state and archetype selection.
    """

    __tablename__ = "places"

    __table_args__ = (
        {"comment": "Real-world places for emotion-aware recommendations"},
    )

    name: Mapped[str] = mapped_column(
        String(100), nullable=False, comment="Place name"
    )
    address: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="Full address"
    )
    city: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True, comment="City"
    )
    district: Mapped[str | None] = mapped_column(
        String(30), nullable=True, comment="District"
    )
    latitude: Mapped[float] = mapped_column(
        Float, nullable=False, comment="Latitude"
    )
    longitude: Mapped[float] = mapped_column(
        Float, nullable=False, comment="Longitude"
    )
    place_type: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True,
        comment="Place type (cafe/park/bookstore/etc)",
    )
    avg_stay_minutes: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="Average stay duration in minutes"
    )
    open_hours: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="Opening hours JSON, e.g. {\"mon\": \"09:00-22:00\"}",
    )
    tags: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="Free tags, e.g. [\"quiet\", \"has_outlet\", \"good_for_work\"]",
    )
    source: Mapped[str | None] = mapped_column(
        String(30), nullable=True, comment="Data source (manual/google/amap)"
    )
    city_id: Mapped[int | None] = mapped_column(
        ForeignKey("cities.id", ondelete="SET NULL"),
        nullable=True, index=True,
        comment="FK to cities table for multi-city support",
    )
    poi_source: Mapped[str | None] = mapped_column(
        String(20), nullable=True,
        comment="POI data source (seed/amap/google)",
    )
    poi_source_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        comment="External POI ID from the source API",
    )
    geofence_radius: Mapped[float | None] = mapped_column(
        Float, nullable=True,
        comment="Geofence radius in meters for this place",
    )
    photo_urls: Mapped[list | None] = mapped_column(
        JSONB, nullable=True, default=list,
        comment="List of photo URLs for this place",
    )
    atmosphere_summary: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        comment="1-2 sentence atmosphere description in Chinese",
    )
    poi_category: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
        comment="Amap POI category (e.g. 咖啡厅, 风景名胜)",
    )
    behavior_affordances: Mapped[list | None] = mapped_column(
        JSONB, nullable=True, default=list,
        comment="Behavior types this place supports (e.g. [solo_sit, study_work])",
    )
    atmosphere_id: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
        comment="Primary atmosphere identifier (soft ref to atmospheres.atmosphere_id)",
    )
    need_scores: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment='{"recovery": float, "exploration": float, "connection": float, "release": float}',
    )
    rating: Mapped[float | None] = mapped_column(
        Float, nullable=True,
        comment="POI rating from source API (1.0-5.0)",
    )
    price_level: Mapped[str | None] = mapped_column(
        String(5), nullable=True,
        comment="Normalized price level: $/$$/$$$",
    )
    popularity_score: Mapped[float | None] = mapped_column(
        Float, nullable=True,
        comment="Popularity score 0.0-1.0 derived from rating and footfall",
    )

    # Relationships
    emotions: Mapped[list["PlaceEmotion"]] = relationship(
        back_populates="place", cascade="all, delete-orphan",
    )
    city_config: Mapped["City | None"] = relationship(back_populates="places")
    atmosphere: Mapped["Atmosphere | None"] = relationship(
        foreign_keys=[atmosphere_id],
        primaryjoin="Place.atmosphere_id == Atmosphere.atmosphere_id",
        viewonly=True,
    )

    def __repr__(self) -> str:
        return f"<Place {self.name} ({self.place_type})>"


class PlaceEmotion(Base, IDMixin, TimestampMixin):
    """Place-emotion association with matching weight.

    Links places to emotion scenarios with a weight (0.00-1.00)
    indicating how well the place matches that emotion-scenario pair.
    """

    __tablename__ = "place_emotions"

    __table_args__ = (
        {"comment": "Place-emotion matching with weights"},
    )

    place_id: Mapped[int] = mapped_column(
        ForeignKey("places.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    emotion_label: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True,
        comment="Matching emotion label",
    )
    scenario_type: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True,
        comment="Matching scenario type",
    )
    weight: Mapped[float] = mapped_column(
        Numeric(3, 2), nullable=False,
        comment="Match weight 0.00-1.00",
    )
    reason: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="Match reason (human annotation)"
    )
    distance_decay_factor: Mapped[float] = mapped_column(
        Float, nullable=False, default=1.0,
        comment="Distance decay factor 0.0-1.0, higher = more affected by distance",
    )
    contextual_attrs: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True, default=None,
        comment="Contextual attributes: {atmosphere, crowd_level, setting, noise_level}",
    )

    # Relationships
    place: Mapped["Place"] = relationship(back_populates="emotions")

    def __repr__(self) -> str:
        return f"<PlaceEmotion place_id={self.place_id} emotion={self.emotion_label}>"
