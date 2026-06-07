"""Pydantic schemas for Places API."""

from pydantic import BaseModel, Field


class NearbyRequest(BaseModel):
    """Request body for nearby place search."""
    lat: float = Field(..., ge=-90, le=90, description="User latitude")
    lng: float = Field(..., ge=-180, le=180, description="User longitude")
    radius_km: float = Field(default=5.0, ge=0.1, le=20.0, description="Search radius in km")
    emotion_filter: str | None = Field(default=None, description="Filter by emotion label")
    city_id: int | None = Field(default=None, description="City ID for scoping")
    limit: int = Field(default=20, ge=1, le=50, description="Max results")


class PlaceResponse(BaseModel):
    """A place with emotion and ranking info."""
    id: int
    public_id: str
    name: str
    address: str | None = None
    latitude: float
    longitude: float
    place_type: str
    avg_stay_minutes: int | None = None
    city_id: int | None = None
    distance_km: float
    emotion_match_score: float
    ranking_score: float
    primary_emotion: str | None = None
    emotion_reason: str | None = None


class TieredNearbyResponse(BaseModel):
    """Tiered nearby search results."""
    close: list[PlaceResponse] = Field(default_factory=list, description="Within 1km")
    nearby: list[PlaceResponse] = Field(default_factory=list, description="1-3km")
    accessible: list[PlaceResponse] = Field(default_factory=list, description="3-5km")


class NearbyResponse(BaseModel):
    """Response for nearby place search."""
    places: list[PlaceResponse]
    total: int
    city_id: int | None = None
