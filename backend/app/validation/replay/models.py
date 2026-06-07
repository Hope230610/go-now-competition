"""Preference replay data models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ReplayEvent(BaseModel):
    """A single event in a replay sequence."""

    event_type: str = Field(description="route_view, route_select, route_start, poi_arrive, route_complete, route_abort")
    scene_type: str = Field(description="Scene type associated with this event")


class ExpectedConvergence(BaseModel):
    """Expected convergence target for a replay scenario."""

    target_scene_type: str
    min_preference_weight: float = Field(ge=0.0, le=1.0)


class ReplayScenario(BaseModel):
    """A replay scenario with initial state and event sequence."""

    scenario_id: str
    description: str = ""
    user_profile_initial: dict[str, float] = Field(
        default_factory=dict,
        description="Initial scene_preferences weights",
    )
    event_sequence: list[ReplayEvent] = Field(min_length=10, max_length=50)
    expected_convergence: ExpectedConvergence


class PreferenceSnapshot(BaseModel):
    """A single snapshot of preference weights after an event."""

    event_index: int
    event_type: str
    scene_type: str
    weights: dict[str, float] = Field(description="scene_type -> weight at this point")


class ReplayResult(BaseModel):
    """Result of replaying a single scenario."""

    scenario_id: str
    snapshots: list[PreferenceSnapshot] = Field(description="One snapshot per event")
    final_weights: dict[str, float] = Field(description="Final preference weights")
    convergence_passed: bool = False
    target_weight_actual: float = 0.0
    target_weight_expected: float = 0.0
    stabilized: bool = False


class DriftCurvePoint(BaseModel):
    """A single point on the preference drift curve."""

    event_index: int
    weights: dict[str, float]


class PreferenceDriftCurve(BaseModel):
    """Time series of preference weights for plotting."""

    scenario_id: str
    scene_types: list[str]
    curve: list[DriftCurvePoint]


class ReplayReport(BaseModel):
    """Aggregated report across all replay scenarios."""

    total_scenarios: int = 0
    convergence_passed: int = 0
    convergence_rate: float = 0.0
    avg_events_to_convergence: float = 0.0
    per_scenario: list[ReplayResult] = Field(default_factory=list)
