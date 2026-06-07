"""Pydantic schemas for User Profile API response."""

from pydantic import BaseModel, Field


class BehaviorStateSummary(BaseModel):
    """User-facing behavior state summary."""
    current_state: str = Field(description="frozen/resistant/activated/exploratory/recovering/overloaded")
    momentum: float = Field(ge=-1.0, le=1.0, description="-1.0 (regressing) to 1.0 (improving)")
    resistance_level: float = Field(ge=0.0, le=1.0)
    fatigue_level: float = Field(ge=0.0, le=1.0)


class PreferenceSummary(BaseModel):
    """Single preference signal summary."""
    signal_key: str
    value: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)


class RecoverySummary(BaseModel):
    """Recovery cycle summary."""
    recovery_velocity: float = Field(description="EMA of positive emotion deltas")
    resilience_score: float = Field(ge=0.0, le=1.0, description="Successful recoveries / total attempts")
    stabilization_window: int = Field(description="Longest consecutive stable sessions")


class TemporalSummary(BaseModel):
    """Temporal behavior pattern summary."""
    preferred_time_slots: list[str] = Field(
        default_factory=list,
        description="e.g., ['morning', 'evening']",
    )
    preferred_days: list[str] = Field(
        default_factory=list,
        description="e.g., ['saturday', 'sunday']",
    )
    session_frequency: float = Field(default=0.0, description="Sessions per week")


class SummaryStats(BaseModel):
    """Aggregate user statistics."""
    total_sessions: int = 0
    total_outings: int = 0
    avg_satisfaction: float | None = Field(None, ge=1.0, le=5.0)
    streak_days: int = 0


class MotivationalContext(BaseModel):
    """Structured data for rendering personalized encouragement."""
    recent_emotion_trend: str = Field(
        default="stable",
        description="improving | stable | declining",
    )
    days_since_last_outing: int | None = None
    recovery_phase: str = Field(
        default="early",
        description="early | mid | stabilized",
    )
    highlight: str | None = Field(
        default=None,
        description="e.g., '连续3天出门了' or '最喜欢安静咖啡馆'",
    )


class UserProfileResponse(BaseModel):
    """Unified user profile aggregating all subsystem data."""
    behavior_state: BehaviorStateSummary | None = None
    preferences: list[PreferenceSummary] = Field(default_factory=list)
    recovery: RecoverySummary | None = None
    temporal: TemporalSummary | None = None
    summary_stats: SummaryStats = Field(default_factory=SummaryStats)
    motivational_context: MotivationalContext = Field(default_factory=MotivationalContext)
    cold_start: bool = Field(default=False, description="True if user has < 5 sessions")
