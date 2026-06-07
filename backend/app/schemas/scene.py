"""Pydantic schemas for Scene entities."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SceneCreate(BaseModel):
    """Schema for creating a new scene."""

    scene_id: str = Field(
        ..., min_length=1, max_length=50,
        description="Unique scene identifier",
    )
    name_zh: str = Field(
        ..., min_length=1, max_length=50,
        description="Chinese display name",
    )
    name_en: str = Field(
        ..., min_length=1, max_length=50,
        description="English display name",
    )
    emotional_needs: list[str] = Field(
        default_factory=list,
        description="Emotion tags this scene satisfies",
    )
    energy_requirement: str = Field(
        default="low",
        description="Energy level: low/moderate/high",
    )
    social_pressure: str = Field(
        default="none",
        description="Social pressure: none/low/moderate/high",
    )
    expected_duration_minutes: dict | None = Field(
        default=None,
        description="Duration range: {min: int, max: int}",
    )
    weather_suitability: list[str] = Field(
        default_factory=lambda: ["any"],
        description="Weather conditions this scene is suitable for",
    )
    spatial_type: str = Field(
        default="both",
        description="Spatial preference: indoor/outdoor/both",
    )
    description: str | None = Field(
        default=None,
        description="Scene description",
    )


class SceneResponse(BaseModel):
    """Schema for scene in API responses."""

    model_config = {"from_attributes": True}

    id: int
    public_id: str
    scene_id: str
    name_zh: str
    name_en: str
    emotional_needs: list[str]
    energy_requirement: str
    social_pressure: str
    expected_duration_minutes: dict | None = None
    weather_suitability: list[str]
    spatial_type: str
    description: str | None = None


class SceneListResponse(BaseModel):
    """Schema for scene list response."""

    scenes: list[SceneResponse]
    total: int
