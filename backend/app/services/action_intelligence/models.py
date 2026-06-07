"""Pydantic models for Action Intelligence Engine."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, model_validator


# --- Enums ---

class ActionArchetype(str, Enum):
    """User action behavior classification."""
    LOW_ACTION = "low_action"
    HESITANT = "hesitant"
    EXPLORER = "explorer"
    EXECUTOR = "executor"


# --- Route Memory ---

class RouteMemory(BaseModel):
    """Lifecycle record of a route from generation to completion/abandonment.

    Derived from route_events aggregation, not independently stored.
    """

    user_id: str
    route_id: str
    emotion: str = ""
    goal: str = ""
    scene: str = ""
    route_features: dict = Field(default_factory=dict)
    generated_at: datetime | None = None
    accepted_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    abandoned_at: datetime | None = None
    feedback_score: float | None = None
    travel_time: int | None = None
    stay_duration: int | None = None
    completion_rate: float = 0.0


# --- Prediction Context ---

class PredictionContext(BaseModel):
    """Input for DeparturePredictor."""

    emotion: str = ""
    goal: str = ""
    scene: str = ""
    route_features: dict = Field(default_factory=dict)
    user_preferences: dict = Field(default_factory=dict)
    historical_behavior: ActionProfile | None = None
    time_of_day: datetime | None = None
    weather: str | None = None
    stop_count: int = 3
    emotion_scene_match: float = 0.5


# --- Action Success Score ---

class ActionSuccessScore(BaseModel):
    """Quantified action success across six factors."""

    accept_rate: float = Field(default=0.5, ge=0.0, le=1.0)
    start_rate: float = Field(default=0.5, ge=0.0, le=1.0)
    completion_rate: float = Field(default=0.5, ge=0.0, le=1.0)
    repeat_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    avg_stay_duration: float = Field(default=0.0, ge=0.0, le=1.0)
    avg_feedback_score: float = Field(default=0.0, ge=0.0, le=1.0)

    @property
    def final_score(self) -> float:
        """Weighted final score."""
        return (
            self.accept_rate * 0.25
            + self.start_rate * 0.20
            + self.completion_rate * 0.25
            + self.repeat_rate * 0.10
            + self.avg_stay_duration * 0.10
            + self.avg_feedback_score * 0.10
        )


# --- Behavior Pattern ---

class BehaviorPattern(BaseModel):
    """Aggregated behavioral insights from route history."""

    total_routes_viewed: int = 0
    total_routes_accepted: int = 0
    total_routes_started: int = 0
    total_routes_completed: int = 0
    total_routes_abandoned: int = 0
    accept_rate: float = 0.0
    start_rate: float = 0.0
    completion_rate: float = 0.0
    avg_completion_rate: float = 0.0
    peak_action_hours: list[int] = Field(default_factory=list)
    preferred_scenes: list[str] = Field(default_factory=list)
    abandonment_triggers: list[str] = Field(default_factory=list)
    streak_current: int = 0
    streak_longest: int = 0


# --- Action Profile ---

class ActionProfile(BaseModel):
    """User action archetype with behavioral statistics."""

    user_id: str
    archetype: ActionArchetype = ActionArchetype.HESITANT
    accept_rate: float = 0.0
    start_rate: float = 0.0
    completion_rate: float = 0.0
    total_routes_viewed: int = 0
    total_routes_accepted: int = 0
    total_routes_completed: int = 0
    behavior_pattern: BehaviorPattern = Field(default_factory=BehaviorPattern)
    classified_at: datetime | None = None


# --- Route Optimization Config ---

class RouteOptimizationConfig(BaseModel):
    """Configurable weights for RouteOptimizer FinalScore."""

    quality_weight: float = Field(default=0.6, ge=0.0, le=1.0)
    departure_weight: float = Field(default=0.4, ge=0.0, le=1.0)
    action_intelligence_enabled: bool = False

    @model_validator(mode="after")
    def _validate_weights_sum(self) -> RouteOptimizationConfig:
        total = self.quality_weight + self.departure_weight
        if abs(total - 1.0) > 0.001:
            raise ValueError(
                f"quality_weight + departure_weight must equal 1.0, got {total}"
            )
        return self


# Resolve forward reference
PredictionContext.model_rebuild()
ActionProfile.model_rebuild()
