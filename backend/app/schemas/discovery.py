"""Pydantic schemas for Discovery Feed API responses."""

from pydantic import BaseModel, Field


class SpaceCurationCard(BaseModel):
    """A curated emotional space card."""
    space_type: str
    title: str
    emotion_match_reason: str
    tags: list[str] = Field(default_factory=list)
    place_id: int | None = None
    coordinates: dict | None = None
    collected: bool = False
    # Reality Layer V1 fields (additive, backward-compatible)
    scene_id: str | None = None
    scene_name: str | None = None
    emotion_rationale: str | None = None
    match_score: float | None = None
    # Emotion Feed enrichment fields
    image_url: str | None = None
    atmosphere_description: str | None = None
    # Emotion Space Map fields
    atmosphere_id: str | None = None
    need_type: str | None = None
    score_breakdown: dict | None = None


class AmbientMemory(BaseModel):
    """Ambient memory narrative from user's recent outing."""
    narrative: str


class ContextualSuggestion(BaseModel):
    """Time and behavior-based gentle suggestion."""
    text: str
    place_id: int | None = None
    coordinates: dict | None = None


class NearbyPlaceSummary(BaseModel):
    """Summary of a nearby place for the discovery feed."""
    id: int
    public_id: str | None = None
    name: str
    address: str | None = None
    place_type: str
    avg_stay_minutes: int | None = None
    city_id: int | None = None
    distance_km: float
    emotion_match_score: float | None = None
    ranking_score: float | None = None
    primary_emotion: str | None = None
    emotion_reason: str | None = None
    latitude: float
    longitude: float
    # Emotion Feed enrichment fields
    image_url: str | None = None
    atmosphere_description: str | None = None


class EmotionSpaceDimensions(BaseModel):
    """Emotion Space Map dimensions for debugging/observability."""
    need_vector: dict[str, float] = Field(default_factory=lambda: {
        "recovery": 0.25, "exploration": 0.25, "connection": 0.25, "release": 0.25,
    })
    atmosphere_preference: str | None = None
    graph_traversal_summary: dict = Field(default_factory=dict)


class DiscoveryFeedResponse(BaseModel):
    """Full discovery feed with three sections."""
    space_curation: list[SpaceCurationCard] = Field(default_factory=list)
    ambient_memory: AmbientMemory | None = None
    contextual_suggestion: ContextualSuggestion | None = None
    nearby_places: list[NearbyPlaceSummary] = Field(default_factory=list)
    emotion_space_dimensions: EmotionSpaceDimensions | None = None
