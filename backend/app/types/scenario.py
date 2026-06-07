"""TypedDict definitions for JSONB columns — Scenario."""

from typing import TypedDict


class ScenarioContext(TypedDict, total=False):
    """Schema for Scenario.scenario_context JSONB field.

    Composite context for the current recommendation scenario.
    Built from rule engine + external data sources.
    """

    time_of_day: str
    day_of_week: str
    weather_condition: str
    temperature_celsius: float
    location_type: str
    user_activity_state: str
    social_context: str
    season: str


class ScenarioMatchedRules(TypedDict, total=False):
    """Schema for Scenario.matched_rules JSONB field.

    List of rule IDs matched during scenario construction.
    """

    rule_ids: list[int]
    rule_codes: list[str]
    match_confidence: float
