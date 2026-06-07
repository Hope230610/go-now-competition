"""Pydantic schemas for Runtime Observatory API responses and P3.3 longitudinal models."""

from datetime import datetime

from pydantic import BaseModel, Field


class ReplayScoringBreakdown(BaseModel):
    """Scoring breakdown for a recommendation item in replay."""
    emotion_match: float | None = None
    scenario_fit: float | None = None
    behavioral_freshness: float | None = None
    diversity_recovery: float | None = None
    novelty_elasticity: float | None = None
    context_relevance: float | None = None
    repetition_penalty: float | None = None
    fatigue_risk: float | None = None
    total: float | None = None


class ReplayItem(BaseModel):
    """Single recommendation item in replay."""
    ranking_position: int
    emotion_match_score: float | None = None
    scenario_fit_score: float | None = None
    confidence: float | None = None
    location_name: str | None = None
    activity_type: str | None = None
    space_archetype: str | None = None
    scoring_breakdown: dict = Field(default_factory=dict)


class ReplayResponse(BaseModel):
    """Full recommendation lifecycle replay for a session."""
    session_id: int
    user_id: int | None = None

    # Emotion
    primary_emotion: str | None = None
    secondary_emotion: str | None = None
    emotion_intensity: float | None = None
    emotion_confidence: float | None = None

    # Behavior state
    behavior_state: str | None = None
    momentum: float | None = None
    resistance_level: float | None = None
    activation_capacity: float | None = None
    fatigue_level: float | None = None
    success_signal: float | None = None

    # Policy
    policy: str | None = None
    policy_source: str | None = None
    strength: float | None = None

    # Freshness
    freshness_repetition_penalty: float | None = None
    freshness_diversity_boost: float | None = None
    freshness_novelty_weight: float | None = None
    freshness_score: float | None = None

    # Recommendation
    recommendation_items: list[ReplayItem] = Field(default_factory=list)
    scoring_components: dict = Field(default_factory=dict)

    # Feedback
    went_outcome: bool | None = None
    satisfaction: int | None = None
    mood_after: str | None = None
    feedback_at: str | None = None

    # Pipeline
    pipeline_path: str | None = None
    strategy_used: str | None = None
    total_items: int = 0


class LoopSignalResponse(BaseModel):
    """Detected recommendation loop."""
    archetype: str
    session_count: int
    severity: str


class RecurrenceSignalResponse(BaseModel):
    """Detected emotional recurrence."""
    emotion: str
    consecutive_sessions: int
    unresolved: bool


class CascadeSignalResponse(BaseModel):
    """Detected fatigue cascade."""
    fatigue_trend: str
    success_trend: str
    consecutive_rising_fatigue: int


class DecaySignalResponse(BaseModel):
    """Detected motivation decay."""
    satisfaction_trend: str
    decline_percentage: float
    window_size: int


class RuntimeHealthResponse(BaseModel):
    """Runtime health summary."""
    health_score: float
    is_healthy: bool
    degradation_signals: list[str] = Field(default_factory=list)
    diversity_entropy: float = 0.0
    recommendation_loops: list[LoopSignalResponse] = Field(default_factory=list)
    emotional_recurrence: RecurrenceSignalResponse | None = None
    fatigue_cascade: CascadeSignalResponse | None = None
    motivation_decay: DecaySignalResponse | None = None


class RuntimeLoopsResponse(BaseModel):
    """Detected recommendation loops."""
    loops: list[LoopSignalResponse] = Field(default_factory=list)
    total_sessions_analyzed: int = 0


class RuntimeDiversityResponse(BaseModel):
    """Diversity metrics."""
    diversity_entropy: float
    place_type_distribution: dict[str, int] = Field(default_factory=dict)
    trend: str = "stable"  # "improving" | "stable" | "declining"


class RuntimeDriftResponse(BaseModel):
    """Prompt drift indicators."""
    prompt_stability_score: float
    recent_snapshots: list[dict] = Field(default_factory=list)
    drift_detected: bool = False


class OrchestrationMetricsResponse(BaseModel):
    """Behavioral orchestration metrics (P3.3)."""
    circulation_success_rate: float = 1.0
    avg_circulation_latency_ms: float = 0.0
    active_loop_count: int = 0
    governance_block_rate: float = 0.0
    queue_depth: int = 0
    in_flight_count: int = 0


# ---------------------------------------------------------------------------
# P3.3 Longitudinal Behavioral Learning schemas
# ---------------------------------------------------------------------------

class RecoveryCycleProfileRead(BaseModel):
    """Read model for recovery cycle profile."""
    user_id: int
    recovery_velocity: float = 0.0
    recovery_duration: float = 0.0
    relapse_interval: float = 0.0
    stabilization_window: int = 0
    resilience_score: float = 0.0
    session_pair_count: int = 0
    confidence: float = 0.0
    last_updated_at: datetime | None = None


class SessionPairAnalysis(BaseModel):
    """Result of analyzing a pair of consecutive emotion sessions."""
    session_a_id: int
    session_b_id: int
    valence_a: float
    valence_b: float
    emotion_delta: float
    state_category: str  # "improved" | "stable" | "declined"
    time_gap_hours: float


class LongitudinalPreferenceStateRead(BaseModel):
    """Read model for a single longitudinal preference state."""
    signal_key: str
    timescale: str
    value: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    observation_count: int = Field(ge=0)
    last_updated_at: datetime
    decay_rate: float
    derived_from: list[int] | None = None


class LongitudinalPreferenceStateWrite(BaseModel):
    """Write model for upserting a longitudinal preference state."""
    signal_key: str
    timescale: str
    value: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    observation_count: int = Field(ge=0)
    decay_rate: float
    derived_from: list[int] | None = None


class TemporalBehaviorProfileRead(BaseModel):
    """Read model for temporal behavior profile."""
    user_id: int
    time_of_day_matrix: dict = Field(default_factory=dict)
    day_of_week_matrix: dict = Field(default_factory=dict)
    session_frequency: float = 0.0
    active_hours: list[int] = Field(default_factory=list)
    confidence: float = 0.0
    last_updated_at: datetime | None = None


class OutcomeEvaluationRead(BaseModel):
    """Read model for an outcome evaluation record."""
    recommendation_id: int
    user_id: int
    evaluation_time: datetime
    emotion_delta: float | None = None
    behavioral_completion: bool = False
    stabilization_signal: float | None = None
    confidence: float = 0.0
    evaluation_window: str = ""


class OutcomeScore(BaseModel):
    """Computed outcome score for a recommendation."""
    recommendation_id: int
    outcome_score: float
    emotion_delta: float | None = None
    stabilization_multiplier: float = 1.0
    behavioral_completion: bool = False
    evaluation_confidence: float = 0.0


class RealityCalibrationRead(BaseModel):
    """Read model for a reality calibration record."""
    user_id: int
    calibration_time: datetime
    predicted_vs_actual: dict = Field(default_factory=dict)
    calibration_score: float = 0.0
    divergence_alerts: list[str] = Field(default_factory=list)


class GovernanceAuditEntry(BaseModel):
    """Read model for a governance audit log entry."""
    user_id: int
    signal_key: str
    creation_rationale: str | None = None
    usage_context: str | None = None
    enforcement_point: str
    timestamp: datetime


class TemporalWeightResult(BaseModel):
    """Result of temporal weight computation."""
    weight: float = 1.0
    time_of_day_value: float = 0.0
    day_of_week_value: float = 0.0
    is_cold_start: bool = True


# ---------------------------------------------------------------------------
# Batch Replay & Delta schemas
# ---------------------------------------------------------------------------

class BatchReplayRequest(BaseModel):
    """Request body for batch replay."""
    session_ids: list[int]


class BatchReplayItemResult(BaseModel):
    """Result of a single session replay within a batch."""
    session_id: int
    status: str  # "success" | "not_found" | "forbidden"
    replay: ReplayResponse | None = None


class BatchReplayResponse(BaseModel):
    """Response for batch replay across multiple sessions."""
    results: list[BatchReplayItemResult]
    total: int
    success_count: int
    not_found_count: int


class ReplayDeltaResponse(BaseModel):
    """Delta comparison between two replay timestamps for a session."""
    session_id: int
    baseline_timestamp: str | None = None
    target_timestamp: str | None = None
    scoring_deltas: dict = Field(default_factory=dict)
    archetype_changed: bool = False
    recommendation_diff: dict = Field(default_factory=dict)
