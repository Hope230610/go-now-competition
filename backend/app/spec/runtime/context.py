"""PipelineContext — Unified runtime state carrier for the Spec-bound pipeline.

Every pipeline step reads from and writes to this context.
Replaces ad-hoc parameter passing with a single, traceable state object.
Supports both legacy pipeline and new cognitive architecture.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.spec.compiler.schema_compiler import (
    CognitiveResolution,
    EmotionAnalysisOutput,
    ExplainabilityTraceOutput,
    MotivationMessageOutput,
    RecommendationOutput,
    ScenarioOutput,
    SpaceMatchingOutput,
)
from app.spec.enforcement.validators import ValidationResult


@dataclass
class ArchetypeSelectionTrace:
    """Complete trace for archetype selection reasoning (Phase 6C).

    Captures the full decision path from scoring to selection,
    including eliminated alternatives and safety check results.
    """

    # -- Top choice ---------------------------------------------------------------
    top_choice_id: str | None = None
    top_choice_name: str | None = None
    top_choice_score: int | None = None
    top_choice_dimension_scores: list[dict] = field(default_factory=list)

    # -- Runner-up ----------------------------------------------------------------
    runner_up_id: str | None = None
    runner_up_name: str | None = None
    runner_up_score: int | None = None

    # -- Score margin -------------------------------------------------------------
    score_margin: int | None = None

    # -- Eliminated archetypes ----------------------------------------------------
    eliminated_archetypes: list[dict] = field(default_factory=list)

    # -- Invariant results --------------------------------------------------------
    invariants_checked: list[dict] = field(default_factory=list)

    # -- Constraint gate results --------------------------------------------------
    constraint_violations: list[dict] = field(default_factory=list)
    constraint_filtered_count: int = 0

    # -- Space requirements snapshot -----------------------------------------------
    space_requirements: dict = field(default_factory=dict)

    # -- Mapping rules applied ----------------------------------------------------
    matching_rules_applied: list[str] = field(default_factory=list)

    # -- Totals -------------------------------------------------------------------
    total_archetypes_scored: int = 0
    total_archetypes_valid: int = 0
    total_archetypes_eliminated: int = 0


@dataclass
class PipelineContext:
    """Unified pipeline state carrier.

    Created by PipelineAdapter, threaded through SpecBoundAIPipeline and
    StepExecutor. Every step reads its inputs and writes its outputs here.
    Traceability fields are populated per-step for observability.
    """

    # -- Identity ---------------------------------------------------------------
    session_id: int
    request_id: str
    trace_id: str

    # -- Input ------------------------------------------------------------------
    user_input: str
    sanitized_input: str | None = None

    # -- Step outputs (set as pipeline progresses) ------------------------------
    emotion_analysis: EmotionAnalysisOutput | None = None
    cognitive_resolution: CognitiveResolution | None = None  # Phase 2: Cognitive Architecture
    space_matching: SpaceMatchingOutput | None = None  # Phase 5.5B: Emotion Space Matching
    scenario_result: ScenarioOutput | None = None
    recommendations: RecommendationOutput | None = None
    motivation_message: MotivationMessageOutput | None = None
    explainability_trace: ExplainabilityTraceOutput | None = None  # Phase 5.5C: Explainability

    # -- Traceability (populated per-step, keyed by step name) ------------------
    compiled_prompts: dict[str, str] = field(default_factory=dict)
    raw_outputs: dict[str, str] = field(default_factory=dict)
    validation_results: dict[str, ValidationResult] = field(default_factory=dict)
    step_latencies_ms: dict[str, int] = field(default_factory=dict)
    fallback_used: dict[str, bool] = field(default_factory=dict)

    # -- Versioning -------------------------------------------------------------
    spec_version: str = "v1"
    runtime_version: str = "0.2.0"
    prompt_version: str = "v1"

    # -- Injection protection ---------------------------------------------------
    injection_blocked: bool = False
    injection_info: dict[str, str | None] = field(default_factory=dict)

    # -- Safety (Phase 6A) ------------------------------------------------------
    crisis_detected: bool = False
    crisis_info: dict[str, str | None] = field(default_factory=dict)
    crisis_response: dict | None = None
    safety_flag: bool = False

    # -- Recommendation decision trace (Phase 6B) --------------------------------
    constraint_violations: list[dict] = field(default_factory=list)
    scored_candidates: list[dict] = field(default_factory=list)
    selected_candidates: list[str] = field(default_factory=list)
    selected_archetype_name: str | None = None  # 6B-Core: selected archetype name
    diversity_applied: bool = False

    # -- Archetype explainability trace (Phase 6C) --------------------------------
    eliminated_archetypes: list[dict] = field(default_factory=list)
    score_margin: int | None = None
    invariants_checked: list[dict] = field(default_factory=list)
    selection_trace: ArchetypeSelectionTrace | None = None

    # -- Post-pipeline audit (Phase 6A) -----------------------------------------
    post_audit_violations: list[dict] = field(default_factory=list)

    # -- P2: Scoring rerank ----------------------------------------------------
    rerank_applied: bool = False
    rerank_scores: dict = field(default_factory=dict)

    # -- P3.1: Freshness adjustment --------------------------------------------
    freshness_adjustment: object | None = None  # FreshnessAdjustment dataclass

    # -- Phase A: Cross-session behavioral state --------------------------------
    user_behavior_state: object | None = None  # UserBehaviorState model instance
    behavioral_context: dict = field(default_factory=dict)
    trajectory_summary: dict = field(default_factory=dict)

    # -- P3.3: Orchestration pre-pipeline context --------------------------------
    orchestration_context: dict = field(default_factory=dict)

    # -- P3-C: Governance enforcement --------------------------------------------
    capability_permissions: object | None = None  # CapabilityPermissions dataclass
    runtime_state: str = "ACTIVE"
    governance_gate_load_ms: float = 0.0

    # -- Action Intent Layer v1 -------------------------------------------------
    action_intent: object | None = None  # ActionIntent dataclass
    recommendation_required: bool = False

    # -- Behavior Control Layer v1 ----------------------------------------------
    behavior_probability: object | None = None  # BehaviorProbability dataclass
    policy_decision: object | None = None  # PolicyDecision dataclass
    intervention_profile: object | None = None  # InterventionProfile dataclass

    # -- Errors -----------------------------------------------------------------
    errors: list[str] = field(default_factory=list)

    # -- Phase: Identity Runtime ------------------------------------------------
    user_id: int | None = None

    # -- Request-scoped location ------------------------------------------------
    user_lat: float | None = None
    user_lng: float | None = None
    user_city: str | None = None
