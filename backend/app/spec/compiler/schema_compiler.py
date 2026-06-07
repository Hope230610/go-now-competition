"""Schema Compiler — Generates Pydantic I/O schemas from Spec definitions.

Provides runtime schema access for validation of AI outputs.
Supports both legacy simple emotion model and new cognitive architecture.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.spec.core.registry import SpecRegistry


# ---------------------------------------------------------------------------
# Cognitive Architecture Types (Phase 2: Emotion Cognitive Architecture)
# ---------------------------------------------------------------------------

class CognitiveAttributes(BaseModel):
    """情绪的认知属性 — 结构化、可计算"""

    energy_level: str = Field(
        description="能量水平: depleted/low/moderate/high/vibrant"
    )
    social_tolerance: str = Field(
        description="社交容忍度: none/minimal/moderate/high/craving"
    )
    movement_capacity: str = Field(
        description="运动能力: none/minimal/mild/moderate/active"
    )
    stimulation_tolerance: str = Field(
        description="刺激容忍度: minimal/low/moderate/high"
    )
    recovery_need: str = Field(
        description="恢复需求: none/mild/moderate/high/critical"
    )
    decision_tolerance: str = Field(
        description="决策容忍度: none/minimal/low/moderate/high"
    )
    preferred_environment: list[str] = Field(
        description="偏好环境: quiet/familiar/bright/social/dynamic/structured/free"
    )


class PsychologicalNeed(BaseModel):
    """推断的心理需求"""

    primary: str = Field(
        description="主要需求: recovery/connection/exploration/comfort/action"
    )
    secondary: str | None = Field(
        default=None,
        description="次要需求"
    )
    reasoning: str = Field(
        description="推断理由"
    )


class BehaviorTendency(BaseModel):
    """行为倾向"""

    type: str = Field(
        description="倾向类型: avoidant/approach/seeking/passive/withdrawal"
    )
    reasoning: str = Field(
        description="确定理由"
    )


class InterventionStrategy(BaseModel):
    """干预策略"""

    strategy_id: str = Field(
        description="策略ID: low_pressure_activation/gentle_accompaniment/exploration_push/social_connection/default_accompaniment"
    )
    description: str = Field(
        description="策略描述"
    )
    behavior_goal: str = Field(
        description="行为目标"
    )
    constraints: dict[str, Any] = Field(
        default_factory=dict,
        description="策略约束"
    )


class RecommendationConstraints(BaseModel):
    """从认知状态派生的推荐约束"""

    max_duration_minutes: int = Field(
        ge=15, le=240,
        description="最大活动时长(分钟)"
    )
    max_decision_points: int = Field(
        ge=1, le=3,
        description="最大决策点数"
    )
    max_social_interaction: str = Field(
        description="最大社交互动: none/low/moderate/high"
    )
    allowed_activity_types: list[str] = Field(
        description="允许的活动类型"
    )
    forbidden_activity_types: list[str] = Field(
        default_factory=list,
        description="禁止的活动类型"
    )
    max_stimulation: str = Field(
        description="最大刺激水平: minimal/low/moderate/high"
    )


class CognitiveResolution(BaseModel):
    """认知解析完整结果"""

    cognitive_attributes: CognitiveAttributes
    psychological_need: PsychologicalNeed
    behavior_tendency: BehaviorTendency
    intervention_strategy: InterventionStrategy
    recommendation_constraints: RecommendationConstraints
    schema_version: str = "cognitive_v1"


class RecommendationExplainability(BaseModel):
    """推荐可解释性 — 每个推荐项的推理链"""

    psychological_need: str = Field(
        description="满足什么心理需求"
    )
    behavior_goal: str = Field(
        description="行为目标是什么"
    )
    why_this_scene: str = Field(
        description="为什么选择这个场景"
    )
    why_low_pressure: str = Field(
        description="为什么采用低压力策略"
    )
    expected_emotional_shift: str = Field(
        description="预期的情绪转变"
    )
    cognitive_reasoning_chain: list[str] = Field(
        default_factory=list,
        description="完整推理链路"
    )


# ---------------------------------------------------------------------------
# Emotion Space Types (Phase 5.5B/5.5C)
# ---------------------------------------------------------------------------

class SpaceRequirementsOutput(BaseModel):
    """Required space dimensions derived from cognitive state."""

    stimulation_range: list[str] = Field(default_factory=list)
    social_pressure_range: list[str] = Field(default_factory=list)
    recovery_range: list[str] = Field(default_factory=list)
    decision_range: list[str] = Field(default_factory=list)
    physical_range: list[str] = Field(default_factory=list)


class DimensionScoreOutput(BaseModel):
    """Score for a single dimension match."""

    dimension: str
    archetype_value: str
    target_range: list[str]
    points: int
    match_type: str  # "exact" | "partial" | "mismatch"


class ScoredArchetypeOutput(BaseModel):
    """An archetype with its matching score."""

    archetype_id: str
    archetype_name_zh: str
    total_score: int
    dimension_scores: list[DimensionScoreOutput] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    invariant_violated: bool = False
    violation_reason: str | None = None


class InvariantCheckOutput(BaseModel):
    """Result of checking a runtime invariant."""

    invariant_id: str
    invariant_name: str
    passed: bool
    details: str


class SpaceMatchingOutput(BaseModel):
    """Output from the emotion space matching step."""

    space_requirements: SpaceRequirementsOutput
    ranked_archetypes: list[ScoredArchetypeOutput]
    matching_rules_applied: list[str]
    invariant_checks: list[InvariantCheckOutput]
    schema_version: str = "v1"


class ExplainabilityTraceOutput(BaseModel):
    """Full explainability trace for a recommendation."""

    emotion: dict = Field(description="Serialized EmotionAnalysisOutput")
    cognitive_state: dict = Field(description="Serialized CognitiveResolution")
    space_requirements: SpaceRequirementsOutput
    matching_rules: list[str] = Field(default_factory=list)
    archetype_match: ScoredArchetypeOutput
    final_recommendation: dict = Field(description="Serialized RecommendationOutput")
    llm_role: str = Field(default="narration_only")
    chain_completeness: bool = Field(default=False)
    schema_version: str = "v1"


# ---------------------------------------------------------------------------
# AI Output Schemas (derived from Spec definitions)
# ---------------------------------------------------------------------------

class EmotionAnalysisOutput(BaseModel):
    """Schema for emotion analysis AI output. Matches Spec definitions."""

    primary_emotion: str
    secondary_emotion: str | None = None
    intensity: int = Field(ge=1, le=10)
    valence: float | None = Field(default=None, description="Valence [-1.0, 1.0]: negative=unpleasant, positive=pleasant")
    arousal: float | None = Field(default=None, description="Arousal [0.0, 1.0]: low=calm, high=excited")
    raw_labels_matched: list[str] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    schema_version: str = "v1"

    # Cognitive Architecture (Phase 2)
    cognitive_attributes: CognitiveAttributes | None = None
    psychological_need: PsychologicalNeed | None = None
    behavior_tendency: BehaviorTendency | None = None
    intervention_strategy: InterventionStrategy | None = None


class ScenarioOutput(BaseModel):
    """Schema for scenario reasoning output."""

    scenario_type: str
    strategy: str
    time_context: str
    confidence: float = Field(ge=0.0, le=1.0)
    matched_rules: list[str]
    schema_version: str = "v1"


class RecommendationItemOutput(BaseModel):
    """Schema for a single recommendation item."""

    title: str = Field(max_length=20)
    description: str = Field(max_length=100)
    reason: str = Field(max_length=80)
    location_name: str
    activity_type: str
    estimated_time: str
    motivation_message: str = Field(max_length=60)
    place_name: str | None = Field(default=None, description="Real place name from POI data")
    place_area: str | None = Field(default=None, description="District or area name")
    place_address: str | None = Field(default=None, description="Full street address from POI data")
    atmosphere_tags: list[str] = Field(default_factory=list, description="Atmosphere descriptors")
    atmosphere_description: str | None = Field(default=None, description="1-2 sentence atmosphere description")
    emotion_rationale: str | None = Field(default=None, description="Why this place matches the user's emotional state")
    map_search_query: str | None = Field(default=None, description="Optimized query for map search")
    latitude: float | None = Field(default=None, description="Place latitude from POI data")
    longitude: float | None = Field(default=None, description="Place longitude from POI data")
    distance_km: float | None = Field(default=None, description="Distance from user in km")
    place_id: int | None = Field(default=None, description="Internal place ID for feedback correlation")
    explainability: RecommendationExplainability | None = None


class RecommendationOutput(BaseModel):
    """Schema for the full recommendation output."""

    items: list[RecommendationItemOutput] = Field(min_length=1, max_length=3)
    schema_version: str = "v1"


class MotivationMessageOutput(BaseModel):
    """Schema for the motivation message output."""

    message: str = Field(max_length=60)
    schema_version: str = "v1"


# ---------------------------------------------------------------------------
# Schema Registry
# ---------------------------------------------------------------------------

# Maps pipeline step name → output Pydantic model class
STEP_OUTPUT_SCHEMAS: dict[str, type[BaseModel]] = {
    "emotion_analysis": EmotionAnalysisOutput,
    "scenario": ScenarioOutput,
    "recommendation": RecommendationOutput,
    "motivation": MotivationMessageOutput,
    "space_matching": SpaceMatchingOutput,
    "explainability": ExplainabilityTraceOutput,
}


def get_step_schema(step_name: str) -> type[BaseModel] | None:
    """Get the Pydantic schema for a pipeline step's output."""
    return STEP_OUTPUT_SCHEMAS.get(step_name)


def validate_step_output(step_name: str, raw_data: dict[str, Any]) -> BaseModel:
    """Validate raw AI output against the step's Spec-defined schema.

    Raises ValueError if validation fails.
    """
    schema_class = get_step_schema(step_name)
    if schema_class is None:
        raise ValueError(f"Unknown pipeline step: {step_name}")

    # Filter to allowed fields
    allowed = schema_class.model_fields.keys()
    filtered = {k: v for k, v in raw_data.items() if k in allowed}

    # Validate and return typed model
    return schema_class.model_validate(filtered)


# ---------------------------------------------------------------------------
# Schema Version Management
# ---------------------------------------------------------------------------

SCHEMA_VERSIONS: dict[str, str] = {
    "emotion_analysis": "v1",
    "scenario": "v1",
    "recommendation": "v1",
    "motivation": "v1",
}


def get_schema_version(step_name: str) -> str:
    """Get the current schema version for a pipeline step."""
    return SCHEMA_VERSIONS.get(step_name, "v1")


# ---------------------------------------------------------------------------
# Prompt Version Management
# ---------------------------------------------------------------------------

PROMPT_VERSIONS: dict[str, str] = {
    "emotion_analysis": "v1",
    "recommendation_generation": "v1",
    "motivation_message": "v1",
}

RUNTIME_VERSION: str = "0.2.0"
