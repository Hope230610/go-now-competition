"""Pydantic schemas for recommendation explainability."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ReasoningChain(BaseModel):
    """Structured reasoning chain for a recommendation.

    Traces: Emotion → Need → Scene → Place
    """

    emotion_tags: list[str] = Field(
        default_factory=list,
        description="Input emotion tags from analysis",
    )
    emotion_intensity: float | None = Field(
        default=None,
        description="Overall emotion intensity (0-10)",
    )
    scene_id: str | None = Field(
        default=None,
        description="Resolved scene identifier",
    )
    scene_name: str | None = Field(
        default=None,
        description="Scene display name in Chinese",
    )
    match_score: float | None = Field(
        default=None,
        ge=0.0, le=1.0,
        description="Scene-place match score",
    )
    rationale_key: str | None = Field(
        default=None,
        description="Template key for display (e.g. fatigue_to_quiet_recovery)",
    )
    emotion_rationale: str | None = Field(
        default=None,
        description="Rendered rationale text for display",
    )


class RecommendationItemExplainability(BaseModel):
    """Explainability data attached to a recommendation item."""

    reasoning_chain: ReasoningChain | None = None
    scene_id: str | None = None
    emotion_rationale: str | None = None


class SceneStatsResponse(BaseModel):
    """Per-scene feedback statistics."""

    scene_id: str
    scene_name: str
    total_feedbacks: int
    positive_rate: float = Field(ge=0.0, le=1.0)
    avg_dwell_seconds: float | None = None


class RecommendationReasonsResponse(BaseModel):
    """Aggregated recommendation reasons for analytics."""

    scene_counts: dict[str, int] = Field(default_factory=dict)
    rationale_counts: dict[str, int] = Field(default_factory=dict)
    total_recommendations: int = 0
