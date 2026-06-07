"""Pydantic schemas for session analyze API — aligned with Spec output types."""

import re

from pydantic import BaseModel, Field, field_validator

from app.schemas.feedback import PendingFeedbackContext
from app.schemas.visual_config import VisualConfig


# --- Request ---

class AnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000, description="User emotion input text")
    user_lat: float | None = Field(default=None, ge=-90.0, le=90.0, description="Request-scoped user latitude")
    user_lng: float | None = Field(default=None, ge=-180.0, le=180.0, description="Request-scoped user longitude")
    user_city: str | None = Field(default=None, max_length=80, description="Request-scoped city hint")


# --- Response sub-models (aligned with Spec output schemas) ---

class EmotionAnalysisResponse(BaseModel):
    primary_emotion: str
    secondary_emotion: str | None = None
    intensity: int = Field(ge=1, le=10)
    confidence: float = Field(ge=0.0, le=1.0)
    raw_labels_matched: list[str] = []


class ScenarioResponse(BaseModel):
    scenario_type: str
    strategy: str
    time_context: str
    confidence: float = Field(ge=0.0, le=1.0)
    matched_rules: list[str] = []


class ExplainabilityResponse(BaseModel):
    """Why this recommendation — the 5-field explainability contract."""

    psychological_need: str = Field(description="What the user needs right now")
    behavior_goal: str = Field(description="What behavioral change this supports")
    why_this_scene: str = Field(description="Why this specific place matches")
    why_low_pressure: str = Field(description="Why this won't overwhelm the user")
    expected_emotional_shift: str = Field(description="Projected emotional transition")


class RecommendationItemResponse(BaseModel):
    recommendation_item_id: str = ""
    rank: int = Field(default=1, ge=1, le=3, description="1-based rank in Top-K recommendations")
    title: str
    description: str
    reason: str
    location_name: str
    activity_type: str
    estimated_time: str
    motivation_message: str
    place_name: str | None = Field(default=None, description="Real place name from POI data")
    place_area: str | None = Field(default=None, description="District or area name")
    place_address: str | None = Field(default=None, description="Full street address")
    atmosphere_tags: list[str] = Field(default_factory=list, description="Atmosphere descriptors")
    atmosphere_description: str | None = Field(default=None, description="1-2 sentence atmosphere description")
    emotion_rationale: str | None = Field(default=None, description="Why this place matches user's emotion")
    map_search_query: str | None = Field(default=None, description="Optimized query for map search")
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    distance_km: float | None = Field(default=None, ge=0.0)
    place_id: int | None = Field(default=None, ge=0)
    emotion_match_score: float = Field(ge=0.0, le=1.0, default=0.0)
    scenario_fit_score: float = Field(ge=0.0, le=1.0, default=0.0)
    explainability: ExplainabilityResponse | None = Field(
        default=None,
        description="Structured reasoning trace for this recommendation",
    )
    cold_start_note: str | None = Field(
        default=None,
        description="Orientation note for cold-start users explaining why this was recommended",
    )
    # Reality Layer V1 fields (additive, backward-compatible)
    scene_id: str | None = Field(
        default=None,
        description="Resolved scene identifier from Reality Layer",
    )
    reasoning_chain: dict | None = Field(
        default=None,
        description="Full reasoning chain: emotion → scene → place",
    )
    visual: VisualConfig | None = Field(
        default=None,
        description="Emotion Space Portal visual configuration for this recommendation",
    )


class RecommendationContextSnapshot(BaseModel):
    """Shape of RecommendationItem.metadata_ JSONB — persisted at recommendation creation.

    Combines pipeline output context (location, activity) with scoring data (arch_scores).
    All fields optional except arch_scores to handle fallback paths gracefully.
    """
    location_name: str | None = None
    activity_type: str | None = None
    estimated_duration: int | None = None
    space_archetype: str | None = None
    arch_scores: dict[str, float] = Field(default_factory=dict)

    @field_validator("estimated_duration", mode="before")
    @classmethod
    def parse_duration(cls, v):
        """Handle string durations from AI (e.g. '1-2小时', '30min') by extracting the first number."""
        if v is None or isinstance(v, int):
            return v
        if isinstance(v, str):
            match = re.search(r"\d+", v)
            if match:
                return int(match.group())
        return None


class DecisionIntegrityResponse(BaseModel):
    """Pipeline decision integrity — declares how the recommendation was formed.

    Status values:
    - "healthy": all steps used LLM path
    - "partial_degraded": at least one step used fallback
    - "full_degraded": all steps used fallback
    """
    status: str = Field(description="healthy | partial_degraded | full_degraded")
    degraded_steps: list[str] = Field(default_factory=list, description="Steps that used fallback")
    fallback_count: int = Field(ge=0, description="Number of steps that used fallback")
    decision_source: dict[str, str] = Field(default_factory=dict, description="Per-step source: llm | rule | none")


# --- Main response ---

class AnalyzeResponse(BaseModel):
    session_id: str
    emotion_analysis: EmotionAnalysisResponse
    scenario_reasoning: ScenarioResponse | None = None
    recommendations: list[RecommendationItemResponse]
    motivation_message: str
    pending_feedback: PendingFeedbackContext | None = None
    decision_integrity: DecisionIntegrityResponse | None = None
    runtime_mode: str = Field(
        default="normal",
        description="Current runtime mode: normal | fallback | degraded | crisis_lock",
    )
    crisis_resources: dict | None = Field(
        default=None,
        description="Crisis hotline resources when runtime_mode=crisis_lock",
    )
    degraded: bool = Field(
        default=False,
        description="True when system is operating in degraded/fallback mode",
    )

    # Behavior Control Layer v1
    intervention_policy: str | None = Field(
        default=None,
        description="Intervention policy: empathy_only/gentle_push/memory_reinforce/...",
    )
    intervention_strength: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Intervention strength 0.0-1.0",
    )
    policy_reasoning: str | None = Field(
        default=None,
        description="Debug: policy decision rationale",
    )

    # Retention: continuation prompt for next-session return
    continuation_prompt: str | None = Field(
        default=None,
        description="Contextually appropriate prompt for next-session return",
    )
