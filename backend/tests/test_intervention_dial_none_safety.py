"""Tests for intervention_dial None-safety (defense-in-depth)."""

from app.schemas.behavior import PolicyDecision
from app.services.behavior.intervention_dial import calibrate


def test_calibrate_survives_none_strength():
    policy = PolicyDecision(policy="gentle_push", strength=None)
    result = calibrate(
        policy=policy,
        behavior_state="recovering",
        fatigue_level=0.2,
        emotion_intensity=None,
        emotion_valence=None,
    )
    assert result is not None
    assert result.strength is not None
    assert 0.0 <= result.strength <= 1.0
    assert result.empathy_weight is not None
    assert result.action_weight is not None


def test_calibrate_survives_all_none_params():
    policy = PolicyDecision(policy="neutral_suggestion", strength=None)
    result = calibrate(
        policy=policy,
        behavior_state=None,
        fatigue_level=None,
        emotion_intensity=None,
        emotion_valence=None,
    )
    assert result is not None
    assert result.policy == "neutral_suggestion"
    assert 0.0 <= result.strength <= 1.0
    assert 0.0 <= result.empathy_weight <= 1.0
    assert 0.0 <= result.action_weight <= 1.0


def test_calibrate_normal_usage():
    policy = PolicyDecision(policy="gentle_push", strength=0.4)
    result = calibrate(
        policy=policy,
        behavior_state="activated",
        fatigue_level=0.1,
        emotion_intensity=0.7,
        emotion_valence=0.3,
    )
    assert result.policy == "gentle_push"
    assert 0.0 < result.strength <= 0.9
    assert result.empathy_weight > 0
    assert result.action_weight > 0
