"""Tests for Behavioral Aggregator — state derivation, momentum, patterns.

Phase A: Runtime Causality

Tests the pure computation functions that derive behavioral state
from feedback outcomes. These tests do NOT require database access.
"""

import pytest
from app.services.behavior.behavior_aggregator import (
    compute_state,
    compute_momentum,
    compute_resistance,
    compute_activation_capacity,
    compute_success_signal,
    extract_patterns,
)


# ---------------------------------------------------------------------------
# State Derivation Tests
# ---------------------------------------------------------------------------

class TestComputeState:
    """Test behavioral state derivation from feedback outcomes."""

    def test_cold_start_returns_resistant(self):
        """New user with 0-1 feedbacks defaults to resistant."""
        assert compute_state([]) == "resistant"
        assert compute_state([{"went_out": True, "satisfaction": 5}]) == "resistant"

    def test_frozen_when_no_success(self):
        """No successful outings in recent sessions → frozen."""
        feedbacks = [
            {"went_out": False, "satisfaction": None},
            {"went_out": False, "satisfaction": None},
            {"went_out": False, "satisfaction": None},
        ]
        assert compute_state(feedbacks) == "frozen"

    def test_resistant_with_partial_success(self):
        """Some success but inconsistent → resistant."""
        feedbacks = [
            {"went_out": True, "satisfaction": 4},
            {"went_out": False, "satisfaction": None},
            {"went_out": True, "satisfaction": 3},
        ]
        assert compute_state(feedbacks) == "resistant"

    def test_activated_with_high_success(self):
        """4+ successful outings → activated."""
        feedbacks = [
            {"went_out": True, "satisfaction": 5},
            {"went_out": True, "satisfaction": 4},
            {"went_out": True, "satisfaction": 4},
            {"went_out": True, "satisfaction": 5},
        ]
        assert compute_state(feedbacks) == "activated"

    def test_exploratory_with_diverse_archetypes(self):
        """4+ success with 3+ different archetypes → exploratory."""
        feedbacks = [
            {"went_out": True, "satisfaction": 5, "archetype": "quiet_cafe"},
            {"went_out": True, "satisfaction": 4, "archetype": "slow_walk"},
            {"went_out": True, "satisfaction": 4, "archetype": "cultural_exploration"},
            {"went_out": True, "satisfaction": 5, "archetype": "active_outdoor"},
        ]
        assert compute_state(feedbacks) == "exploratory"

    def test_overloaded_with_high_intensity(self):
        """High success but consistently high intensity → overloaded."""
        feedbacks = [
            {"went_out": True, "satisfaction": 4, "intensity": 8},
            {"went_out": True, "satisfaction": 5, "intensity": 9},
            {"went_out": True, "satisfaction": 4, "intensity": 8},
        ]
        assert compute_state(feedbacks) == "overloaded"

    def test_recovering_with_improving_trajectory(self):
        """Improving trajectory from earlier failures → recovering."""
        feedbacks = [
            {"went_out": False, "satisfaction": None},
            {"went_out": False, "satisfaction": None},
            {"went_out": True, "satisfaction": 4},
            {"went_out": True, "satisfaction": 5},
        ]
        assert compute_state(feedbacks) == "recovering"

    def test_activated_requires_minimum_success(self):
        """Activated requires 4+ success, not 3."""
        feedbacks = [
            {"went_out": True, "satisfaction": 5},
            {"went_out": True, "satisfaction": 4},
            {"went_out": True, "satisfaction": 4},
        ]
        # Only 3 successes — should be resistant, not activated
        assert compute_state(feedbacks) == "resistant"


# ---------------------------------------------------------------------------
# Momentum Tests
# ---------------------------------------------------------------------------

class TestComputeMomentum:
    """Test momentum computation from success signal slope."""

    def test_cold_start_zero_momentum(self):
        """Few feedbacks → zero momentum."""
        assert compute_momentum([]) == 0.0
        assert compute_momentum([{"went_out": True, "satisfaction": 5}]) == 0.0

    def test_positive_momentum_with_improving(self):
        """Improving success → positive momentum."""
        feedbacks = [
            {"went_out": False, "satisfaction": None},
            {"went_out": False, "satisfaction": None},
            {"went_out": True, "satisfaction": 4},
            {"went_out": True, "satisfaction": 5},
            {"went_out": True, "satisfaction": 5},
            {"went_out": True, "satisfaction": 4},
        ]
        momentum = compute_momentum(feedbacks)
        assert momentum > 0.0

    def test_negative_momentum_with_declining(self):
        """Declining success → negative momentum."""
        feedbacks = [
            {"went_out": True, "satisfaction": 5},
            {"went_out": True, "satisfaction": 4},
            {"went_out": True, "satisfaction": 4},
            {"went_out": False, "satisfaction": None},
            {"went_out": False, "satisfaction": None},
            {"went_out": False, "satisfaction": None},
        ]
        momentum = compute_momentum(feedbacks)
        assert momentum < 0.0

    def test_zero_momentum_with_stable(self):
        """Consistent success → near-zero momentum."""
        feedbacks = [
            {"went_out": True, "satisfaction": 4},
            {"went_out": True, "satisfaction": 4},
            {"went_out": True, "satisfaction": 4},
            {"went_out": True, "satisfaction": 4},
        ]
        momentum = compute_momentum(feedbacks)
        assert abs(momentum) < 0.3


# ---------------------------------------------------------------------------
# Resistance Tests
# ---------------------------------------------------------------------------

class TestComputeResistance:
    """Test resistance computation."""

    def test_zero_resistance_all_success(self):
        """All went_out → low resistance."""
        feedbacks = [
            {"went_out": True, "satisfaction": 5},
            {"went_out": True, "satisfaction": 4},
        ]
        assert compute_resistance(feedbacks) == 0.0

    def test_high_resistance_all_failure(self):
        """None went_out → high resistance."""
        feedbacks = [
            {"went_out": False, "satisfaction": None},
            {"went_out": False, "satisfaction": None},
        ]
        assert compute_resistance(feedbacks) == 1.0

    def test_neutral_default_no_feedback(self):
        """No feedback → neutral 0.5."""
        assert compute_resistance([]) == 0.5


# ---------------------------------------------------------------------------
# Pattern Extraction Tests
# ---------------------------------------------------------------------------

class TestExtractPatterns:
    """Test behavioral pattern extraction from interaction logs."""

    def test_empty_logs_no_patterns(self):
        """No logs → no patterns."""
        assert extract_patterns([]) == []

    def test_few_logs_no_patterns(self):
        """Fewer than 3 feedback events → no patterns."""
        logs = [
            {"event_type": "feedback_submitted", "event_data": {"went_out": True}},
            {"event_type": "feedback_submitted", "event_data": {"went_out": True}},
        ]
        assert extract_patterns(logs) == []

    def test_archetype_emotion_pattern(self):
        """Consistent archetype+emotion success → pattern detected."""
        logs = [
            {"event_type": "feedback_submitted", "event_data": {
                "went_out": True, "archetype": "quiet_cafe", "emotion": "fatigue"
            }},
            {"event_type": "feedback_submitted", "event_data": {
                "went_out": True, "archetype": "quiet_cafe", "emotion": "fatigue"
            }},
            {"event_type": "feedback_submitted", "event_data": {
                "went_out": True, "archetype": "quiet_cafe", "emotion": "fatigue"
            }},
        ]
        patterns = extract_patterns(logs)
        assert any("cafe" in p and "fatigue" in p for p in patterns)

    def test_low_pressure_pattern(self):
        """Consistent low-pressure success → pattern detected."""
        logs = [
            {"event_type": "feedback_submitted", "event_data": {
                "went_out": True, "intervention_type": "low_pressure_activation"
            }},
            {"event_type": "feedback_submitted", "event_data": {
                "went_out": True, "intervention_type": "low_pressure_activation"
            }},
            {"event_type": "feedback_submitted", "event_data": {
                "went_out": True, "intervention_type": "low_pressure_activation"
            }},
        ]
        patterns = extract_patterns(logs)
        assert "low_pressure_works" in patterns


# ---------------------------------------------------------------------------
# State Loader Tests
# ---------------------------------------------------------------------------

class TestStateLoader:
    """Test state_loader functions."""

    def test_behavioral_context_empty_state(self):
        """None state → empty context."""
        from app.services.behavior.state_loader import load_behavioral_context
        assert load_behavioral_context(None) == {}

    def test_trajectory_summary_empty_state(self):
        """None state → unknown trajectory."""
        from app.services.behavior.state_loader import build_trajectory_summary
        summary = build_trajectory_summary(None)
        assert summary["direction"] == "unknown"

    def test_momentum_direction(self):
        """Test momentum to direction conversion."""
        from app.services.behavior.state_loader import _momentum_direction
        assert _momentum_direction(0.5) == "upward"
        assert _momentum_direction(-0.5) == "downward"
        assert _momentum_direction(0.0) == "stable"
        assert _momentum_direction(0.05) == "stable"
