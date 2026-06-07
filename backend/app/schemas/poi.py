"""Pydantic schemas for POI retrieval service."""

from __future__ import annotations

from pydantic import BaseModel, Field


class POICandidate(BaseModel):
    """A real-world POI candidate for recommendation grounding."""

    place_id: int | None = Field(default=None, description="DB place ID if from seed/cache")
    name: str = Field(..., description="Real place name, e.g. '天目里'")
    address: str | None = Field(default=None, description="Full address")
    latitude: float = Field(..., description="Place latitude")
    longitude: float = Field(..., description="Place longitude")
    city: str = Field(default="", description="City name")
    district: str | None = Field(default=None, description="District name")
    atmosphere_attrs: dict | None = Field(
        default=None,
        description="Atmosphere attributes: {atmosphere, crowd_level, setting, noise_level}",
    )
    atmosphere_summary: str | None = Field(
        default=None,
        description="1-2 sentence atmosphere description in Chinese",
    )
    photo_urls: list[str] = Field(default_factory=list, description="Place photo URLs")
    poi_source: str = Field(default="seed", description="Data source: seed/amap/fallback")
    emotion_match_score: float = Field(default=0.0, ge=0, le=1, description="Emotion match score")
    distance_km: float | None = Field(default=None, description="Distance from user in km")
