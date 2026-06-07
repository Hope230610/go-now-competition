"""Pydantic schemas for PlaceScene, BehaviorAffordance, and PlaceMatchResult."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PlaceSceneCreate(BaseModel):
    """Schema for creating a place-scene association."""

    place_id: int = Field(..., description="FK to places table")
    scene_id: str = Field(..., min_length=1, max_length=50, description="Scene identifier")
    affinity: float = Field(default=0.5, ge=0.0, le=1.0, description="Affinity score")
    source: str = Field(default="seed", description="Source: seed/inferred/feedback")


class PlaceSceneResponse(BaseModel):
    """Schema for place-scene association in API responses."""

    model_config = {"from_attributes": True}

    id: int
    place_id: int
    scene_id: str
    affinity: float
    source: str


class BehaviorAffordanceCreate(BaseModel):
    """Schema for creating a behavior affordance."""

    place_id: int = Field(..., description="FK to places table")
    affordance_type: str = Field(
        ..., min_length=1, max_length=30,
        description="Behavior type",
    )
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    source: str = Field(default="seed", description="Source: seed/inferred/feedback")


class BehaviorAffordanceResponse(BaseModel):
    """Schema for behavior affordance in API responses."""

    model_config = {"from_attributes": True}

    id: int
    place_id: int
    affordance_type: str
    confidence: float
    source: str


class PlaceMatchResult(BaseModel):
    """Schema for a scene-matched place result."""

    place_id: int
    public_id: str
    place_name: str
    scene_id: str
    match_score: float = Field(ge=0.0, le=1.0)
    score_breakdown: dict = Field(default_factory=dict)
    latitude: float
    longitude: float
    address: str | None = None
    place_type: str | None = None


class PlaceMatchResponse(BaseModel):
    """Schema for place matching results."""

    matches: list[PlaceMatchResult]
    scene_id: str
    total: int
