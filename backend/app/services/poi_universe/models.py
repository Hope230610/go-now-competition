"""UnifiedPOI — single representation for POIs from any source."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.services.ugc.models import UGCFeatureVector


class PlaceEmotionData(BaseModel):
    """Emotion profile data attached to a UnifiedPOI."""

    emotion_scores: dict[str, float] = Field(default_factory=dict)
    recovery_scores: dict[str, float] = Field(default_factory=dict)
    scene_tags: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class UnifiedPOI(BaseModel):
    """Unified POI representation across seed, amap, and feedback sources."""

    id: str = Field(description="Unique identifier (place_id or amap poi_id)")
    name: str
    lat: float
    lng: float
    source: str = Field(description="Data source: seed/amap/feedback")
    scene_id: str = Field(default="", description="Primary scene association")
    tags: list[str] = Field(default_factory=list, description="Scene/emotion tags")
    ugc_features: UGCFeatureVector | None = None
    emotion_features: PlaceEmotionData | None = Field(
        default=None,
        description="Emotion Space Map profile from place_emotion_profiles",
    )
    price_level: str | None = None
    rating: float | None = None
    address: str | None = None
    place_type: str | None = None
    match_score: float = Field(default=0.5, ge=0.0, le=1.0)
    score_breakdown: dict = Field(default_factory=dict)
