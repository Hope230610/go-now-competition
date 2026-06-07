"""Pydantic schemas for Emotion Route Planner."""

from __future__ import annotations

import enum
from datetime import datetime

from pydantic import BaseModel, Field

# Re-export RecoveryGoal for convenience
from app.services.route_planner.recovery_goal import RecoveryGoal


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class QueueTolerance(str, enum.Enum):
    NONE = "none"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class PacePreference(str, enum.Enum):
    SLOW = "slow"
    NORMAL = "normal"
    FAST = "fast"


class FoodPreference(str, enum.Enum):
    ANY = "any"
    GOOD = "good"
    PREMIUM = "premium"


class AdjustmentType(str, enum.Enum):
    LESS_WALKING = "less_walking"
    LESS_QUEUING = "less_queuing"
    TIME_PRIORITY = "time_priority"
    FOOD_PRIORITY = "food_priority"
    RELAXATION_PRIORITY = "relaxation_priority"


class RouteFeedbackAction(str, enum.Enum):
    LIKE = "like"
    DISLIKE = "dislike"
    SKIP = "skip"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class EliminatedReasonCategory(str, enum.Enum):
    """Why a POI was eliminated from route consideration."""
    TIME_EXCEED = "time_exceed"
    DISTANCE_EXCEED = "distance_exceed"
    QUEUE_RISK = "queue_risk"
    CROWD_RISK = "crowd_risk"
    BUDGET_EXCEED = "budget_exceed"
    LOW_EMOTION_FIT = "low_emotion_fit"
    DUPLICATE_SCENE = "duplicate_scene"
    LOW_SCORE = "low_score"


# ---------------------------------------------------------------------------
# Core domain objects
# ---------------------------------------------------------------------------

class ConstraintSet(BaseModel):
    """Parsed constraints from user intent."""

    time_budget_minutes: int = Field(
        default=120, ge=30, le=480,
        description="Total time budget in minutes",
    )
    max_walking_distance_meters: int = Field(
        default=3000, ge=200, le=10000,
        description="Maximum total walking distance in meters",
    )
    queue_tolerance: QueueTolerance = Field(
        default=QueueTolerance.MODERATE,
        description="Queue tolerance level",
    )
    food_preference: FoodPreference = Field(
        default=FoodPreference.ANY,
        description="Food quality preference",
    )
    pace: PacePreference = Field(
        default=PacePreference.NORMAL,
        description="Walking pace preference",
    )
    budget_level: str = Field(
        default="medium",
        description="Budget level: low/medium/high",
    )


class RouteStop(BaseModel):
    """A single stop on a route."""

    place_id: int
    place_name: str
    stop_type: str = Field(description="Recovery sequence stop type (rest, explore, etc.)")
    scene_id: str
    latitude: float
    longitude: float
    address: str | None = None
    estimated_arrival_minutes: int = Field(
        description="Minutes from route start to arrival at this stop",
    )
    estimated_dwell_minutes: int = Field(
        description="Recommended dwell time at this stop",
    )
    stop_reason: str = Field(
        description="Why this stop fits the recovery arc",
    )
    crowd_risk: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="Estimated crowd risk (0=empty, 1=packed)",
    )


class RouteLeg(BaseModel):
    """Travel segment between two consecutive stops."""

    from_place_id: int
    to_place_id: int
    distance_meters: int
    estimated_walk_minutes: int


class RouteScoreBreakdown(BaseModel):
    """Per-dimension score details."""

    emotion_fit: float = Field(ge=0.0, le=1.0)
    distance_cost: float = Field(ge=0.0, le=1.0)
    time_cost: float = Field(ge=0.0, le=1.0)
    crowd_risk: float = Field(ge=0.0, le=1.0)
    preference_match: float = Field(ge=0.0, le=1.0)
    novelty: float = Field(ge=0.0, le=1.0)
    recovery_value: float = Field(ge=0.0, le=1.0)
    history_affinity: float = Field(
        default=0.5, ge=0.0, le=1.0,
        description="Preference history match score",
    )


class RouteExplanation(BaseModel):
    """Human-readable explanation of a route's scoring."""

    overall_summary: str
    dimension_explanations: dict[str, str] = Field(
        description="Per-dimension human-readable explanation",
    )
    tradeoff_notes: list[str] = Field(
        default_factory=list,
        description="What this route sacrifices",
    )


class EliminatedPOI(BaseModel):
    """A POI that was considered but not included in the final route."""

    place_id: str
    place_name: str
    reason: str = Field(description="Human-readable Chinese reason for elimination")
    reason_category: EliminatedReasonCategory


class RouteScore(BaseModel):
    """Composite route score with breakdown."""

    final_score: float = Field(ge=0.0, le=1.0)
    breakdown: RouteScoreBreakdown
    explanation: RouteExplanation


class RoutePlan(BaseModel):
    """A complete route plan."""

    route_id: str
    title: str = Field(description="Route title derived from emotional arc")
    stops: list[RouteStop]
    legs: list[RouteLeg]
    total_distance_meters: int
    estimated_total_minutes: int
    route_score: RouteScore
    risk_notes: list[str] = Field(default_factory=list)
    recovery_narrative: list[dict] = Field(
        default_factory=list,
        description="Per-step recovery narrative with step_number, scene_type, "
                    "place_name, duration_minutes, description",
    )
    tradeoff: TradeoffResult | None = Field(
        default=None,
        description="Tradeoff analysis result with gains/sacrifices/explanation",
    )
    why_this_route: list[str] = Field(
        default_factory=list,
        description="Delivery explainability: concise reasons this route was chosen",
    )
    constraint_satisfaction: dict[str, dict] = Field(
        default_factory=dict,
        description="Per-constraint satisfaction status and score",
    )
    tradeoffs: list[dict] = Field(
        default_factory=list,
        description="Delivery-facing tradeoff summaries",
    )
    source: str = Field(
        default="enhanced",
        description="Route source: enhanced/local_fast_path/fallback",
    )
    degraded: bool = Field(
        default=False,
        description="True when route was generated through a degraded/local path",
    )
    reality_verified: bool = Field(
        default=False,
        description="True when route stops and legs were verified by a map provider",
    )
    execution_level: str = Field(
        default="local_estimated",
        description="Execution confidence: amap_verified/amap_poi_estimated_route/local_estimated",
    )


# ---------------------------------------------------------------------------
# Emotion -> Need -> Sequence
# ---------------------------------------------------------------------------

class EmotionNeedResult(BaseModel):
    """Output of EmotionNeedMapper."""

    emotion: str
    need: str
    route_style: str
    recovery_sequence: list[str] = Field(
        description="Ordered list of stop types forming the recovery arc",
    )


class ParsedIntent(BaseModel):
    """LLM-parsed user intent from natural language input."""

    primary_goal: str = Field(
        default="放松",
        description="Primary goal: 放松/释放压力/探索/社交/恢复能量",
    )
    mood: str = Field(
        default="neutral",
        description="Detected mood tag matching recovery_sequences vocabulary",
    )
    duration_minutes: int = Field(
        default=120, ge=30, le=480,
        description="Time budget in minutes",
    )
    travel_radius_km: float = Field(
        default=3.0, ge=0.5, le=20.0,
        description="Travel radius in km",
    )
    food_required: bool = Field(
        default=False,
        description="Whether user wants food/drink stops",
    )
    queue_tolerance: str = Field(
        default="moderate",
        description="Queue tolerance: none/low/moderate",
    )
    walking_preference: str = Field(
        default="moderate",
        description="Walking preference: minimal/moderate/active",
    )
    budget_level: str = Field(
        default="medium",
        description="Budget level: low/medium/high",
    )
    companions: str = Field(
        default="solo",
        description="Companions: solo/couple/friends/family",
    )
    must_have: list[str] = Field(
        default_factory=list,
        description="Must-have elements: e.g. 咖啡, 自然环境",
    )
    avoid: list[str] = Field(
        default_factory=list,
        description="Elements to avoid: e.g. 人多, 嘈杂",
    )

    def to_constraint_set(self) -> ConstraintSet:
        """Map ParsedIntent back to ConstraintSet for backward compatibility."""
        queue_map = {
            "none": QueueTolerance.NONE,
            "low": QueueTolerance.LOW,
            "moderate": QueueTolerance.MODERATE,
            "high": QueueTolerance.HIGH,
        }
        walk_map = {
            "minimal": (PacePreference.SLOW, 1000),
            "moderate": (PacePreference.NORMAL, 3000),
            "active": (PacePreference.FAST, 5000),
        }
        food_map = {
            "low": FoodPreference.ANY,
            "medium": FoodPreference.GOOD,
            "high": FoodPreference.PREMIUM,
        }
        pace, max_walk = walk_map.get(self.walking_preference, (PacePreference.NORMAL, 3000))
        return ConstraintSet(
            time_budget_minutes=self.duration_minutes,
            max_walking_distance_meters=max_walk,
            queue_tolerance=queue_map.get(self.queue_tolerance, QueueTolerance.MODERATE),
            food_preference=food_map.get(self.budget_level, FoodPreference.ANY),
            pace=pace,
        )


# ---------------------------------------------------------------------------
# Request / Response
# ---------------------------------------------------------------------------

class RoutePlanRequest(BaseModel):
    """Request for route planning."""

    emotion: str = Field(description="Primary emotion tag")
    user_lat: float = Field(description="User latitude")
    user_lng: float = Field(description="User longitude")
    time_budget_minutes: int = Field(
        default=120, ge=30, le=480,
        description="Time budget in minutes",
    )
    constraints: ConstraintSet | None = Field(
        default=None,
        description="Explicit constraints (overrides parsed defaults)",
    )
    user_text: str | None = Field(
        default=None,
        description="Raw user input for intent parsing",
    )
    poi_names: list[str] = Field(
        default_factory=list,
        description="User-provided real store/place names to resolve before planning",
    )
    departure_time: datetime | None = Field(
        default=None,
        description="Planned departure time for timeline generation",
    )
    weather: str | None = Field(
        default=None,
        description="Current weather condition: sunny/cloudy/rainy/hot/cold",
    )


class RoutePlanResponse(BaseModel):
    """Response containing route options."""

    routes: list[RoutePlan]
    emotion_context: EmotionNeedResult
    constraints_applied: ConstraintSet
    generation_time_ms: int
    fallback_message: str | None = None
    recovery_goal: str | None = Field(
        default=None,
        description="Recovery goal identifier (e.g. restore_energy)",
    )
    recovery_goal_label: str | None = Field(
        default=None,
        description="Chinese display label for the recovery goal",
    )
    recovery_goal_description: str | None = Field(
        default=None,
        description="One-line recovery intent description",
    )
    recovery_narrative: list[dict] = Field(
        default_factory=list,
        description="Top-level recovery narrative for the recommended route",
    )
    timeline: list[dict] | None = Field(
        default=None,
        description="Executable timeline with real arrival/leave times",
    )
    departure_time: str | None = Field(
        default=None,
        description="Departure time formatted as HH:MM",
    )
    emotion_map_confidence: float = Field(
        default=0.5, ge=0.0, le=1.0,
        description="Overall Emotion Space Map data density confidence",
    )
    eliminated_pois: list[EliminatedPOI] = Field(
        default_factory=list,
        description="POIs considered but not included, with elimination reasons",
    )
    cold_start: bool = Field(
        default=False,
        description="True when the user has no historical preference data",
    )
    route_plan_id: str | None = Field(
        default=None,
        description="Persisted route plan ID (from route_plans table)",
    )
    source: str = Field(
        default="enhanced",
        description="Response source: enhanced/local_fast_path/fallback",
    )
    degraded: bool = Field(
        default=False,
        description="True when external dependency failure or timeout affected generation",
    )
    degraded_reasons: list[str] = Field(
        default_factory=list,
        description="Non-blocking degradation reasons collected during generation",
    )
    dependency_status: dict[str, str] = Field(
        default_factory=dict,
        description="Status of optional dependencies such as Gemini and Amap",
    )
    reality_verified: bool = Field(
        default=False,
        description="True when the recommended route was verified by a map provider",
    )
    execution_level: str = Field(
        default="local_estimated",
        description="Execution confidence: amap_verified/amap_poi_estimated_route/local_estimated",
    )


class RouteAdjustRequest(BaseModel):
    """Request to adjust route ranking."""

    route_id: str
    adjustment_type: AdjustmentType
    additional_constraints: ConstraintSet | None = None


class RouteAdjustResponse(BaseModel):
    """Response after route adjustment."""

    routes: list[RoutePlan]
    adjustment_applied: str
    original_route_id: str


class RouteFeedbackRequest(BaseModel):
    """Route-level feedback."""

    feedback_action: RouteFeedbackAction
    stops_visited: int | None = Field(
        default=None, ge=0,
        description="Number of stops visited before feedback",
    )


class RouteFeedbackStatsResponse(BaseModel):
    """Aggregated route feedback statistics."""

    route_id: str
    completion_rate: float
    avg_stops_visited: float
    route_sentiment: float
    total_feedbacks: int


class LLMRouteStopCandidate(BaseModel):
    """A single stop proposed by the LLM route planner."""

    place_id: int
    place_name: str
    stop_type: str
    scene_id: str = ""
    reasoning: str = Field(
        description="Why this stop fits the recovery arc",
    )
    estimated_dwell_minutes: int = Field(default=30, ge=5, le=120)


class LLMRouteCandidate(BaseModel):
    """A route candidate proposed by the LLM route planner."""

    stop_sequence: list[LLMRouteStopCandidate] = Field(
        min_length=2, max_length=4,
    )
    reasoning: str = Field(
        description="Overall reasoning for this route's stop ordering",
    )
    strategy: str = Field(
        description="Route strategy: recovery_focused/preference_aligned/exploratory",
    )


# ---------------------------------------------------------------------------
# Emotion Space Map
# ---------------------------------------------------------------------------

class PlaceEmotionProfileSchema(BaseModel):
    """Pydantic model for place emotion profile data."""

    emotion_scores: dict[str, float] = Field(
        default_factory=dict,
        description="8-dim emotion scores: quiet/social/recovery/novelty/energy/nature/foodie/creative",
    )
    recovery_scores: dict[str, float] = Field(
        default_factory=dict,
        description="5-dim recovery goal affinity scores",
    )
    scene_tags: list[str] = Field(
        default_factory=list,
        description="Scene tags for this POI",
    )
    confidence: float = Field(
        default=0.5, ge=0.0, le=1.0,
        description="Confidence of the emotion profile",
    )


# ---------------------------------------------------------------------------
# Route Replanning
# ---------------------------------------------------------------------------

class RouteReplanRequest(BaseModel):
    """Request to replan an in-progress route."""

    original_route_id: str = Field(description="Original route ID to replan")
    completed_poi_ids: list[str] = Field(
        default_factory=list,
        description="POI IDs the user has already visited",
    )
    updated_constraints: ConstraintSet | None = Field(
        default=None,
        description="Updated constraints (e.g. reduced time budget)",
    )
    replan_reason: str = Field(
        default="other",
        description="Reason: time_delay/preference_change/weather/venue_closed/other",
    )
    user_lat: float | None = Field(default=None, description="Current user latitude")
    user_lng: float | None = Field(default=None, description="Current user longitude")
    weather: str | None = Field(default=None, description="Current weather")


class RouteReplanResponse(BaseModel):
    """Response from route replanning."""

    route: RoutePlan
    replan_status: str = Field(
        default="complete",
        description="Replan status: complete/partial/unchanged",
    )
    adjustments_applied: list[str] = Field(
        default_factory=list,
        description="List of constraint adjustments applied (e.g. time_relaxed)",
    )
    completed_stops_count: int = Field(
        default=0, description="Number of completed stops preserved",
    )
    new_stops_count: int = Field(
        default=0, description="Number of new stops generated",
    )
    remaining_time_minutes: int = Field(
        default=0, description="Remaining time budget after completed stops",
    )


# ---------------------------------------------------------------------------
# Tradeoff Engine
# ---------------------------------------------------------------------------

class TradeoffTag(BaseModel):
    """A single gain or sacrifice tag for a route."""

    dimension: str = Field(
        description="Scoring dimension name (e.g. ugc_fit, time_cost)",
    )
    direction: str = Field(
        description="gain or sacrifice",
    )
    label: str = Field(
        description="Human-readable Chinese label (e.g. '环境安静·排队少')",
    )
    delta: float = Field(
        description="Numeric difference from next-best route on this dimension",
    )


class TradeoffResult(BaseModel):
    """Tradeoff analysis result for a single route."""

    gains: list[TradeoffTag] = Field(
        default_factory=list,
        description="Dimensions where this route excels vs others",
    )
    sacrifices: list[TradeoffTag] = Field(
        default_factory=list,
        description="Dimensions where this route is weaker vs others",
    )
    explanation: str = Field(
        default="",
        description="1-2 sentence natural language explanation of why this route",
    )
    route_label: str = Field(
        default="",
        description="Strategy label: 恢复优先/探索优先/效率优先/美食优先/性价比优先",
    )
