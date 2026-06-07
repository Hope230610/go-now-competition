"""Pydantic schemas for EmotionSceneRule entities."""

from __future__ import annotations

from pydantic import BaseModel, Field


class EmotionSceneRuleCreate(BaseModel):
    """Schema for creating an emotion-scene mapping rule."""

    emotion_tag: str = Field(
        ..., min_length=1, max_length=30,
        description="Emotion label (e.g. 疲劳, 压力)",
    )
    intensity_min: float = Field(
        default=0.0, ge=0.0, le=10.0,
        description="Minimum intensity (0.0-10.0)",
    )
    intensity_max: float = Field(
        default=10.0, ge=0.0, le=10.0,
        description="Maximum intensity (0.0-10.0)",
    )
    scene_id: str = Field(
        ..., min_length=1, max_length=50,
        description="Target scene identifier",
    )
    base_confidence: float = Field(
        default=0.5, ge=0.0, le=1.0,
        description="Base confidence [0.0, 1.0]",
    )
    weight: float = Field(
        default=1.0, ge=0.0, le=2.0,
        description="Weight multiplier [0.0, 2.0]",
    )


class EmotionSceneRuleResponse(BaseModel):
    """Schema for emotion-scene rule in API responses."""

    model_config = {"from_attributes": True}

    id: int
    emotion_tag: str
    intensity_min: float
    intensity_max: float
    scene_id: str
    base_confidence: float
    weight: float


class SceneCandidate(BaseModel):
    """Schema for a resolved scene candidate."""

    scene_id: str
    name_zh: str
    score: float
    confidence: float | None = None


class SceneResolutionResult(BaseModel):
    """Schema for scene resolution output."""

    candidates: list[SceneCandidate]
    input_tags: list[str]
    input_confidence: float | None = None
    low_confidence: bool = False
