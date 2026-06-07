"""Tests for Adaptive Scoring — preference-modulated scoring weights.

Phase 3.2: Adaptive Behavioral Runtime

Tests the AdaptiveScoringService: cold start fallback, preference
affinity, behavioral alignment, recovery compatibility, decision
friction, weight bounds, and confidence gating.
"""

import pytest
from unittest.mock import MagicMock

from app.schemas.preferences import PreferenceProfile, PreferenceSignalRead
from app.services.scoring_service import (
    ScoringService,
    AdaptiveScoringService,
    WEIGHTS,
    SIGNAL_CONFIDENCE_THRESHOLD,
)


def _make_signal(key, value, confidence):
    return PreferenceSignalRead(
        signal_key=key,
        value=value,
        confidence=confidence,
        observation_count=int(confidence * 10),
        last_updated_at=None,
        decay_rate=14.0,
        stability_score=confidence,
    )


def _make_context():
    ctx = MagicMock()
    ctx.scenario_result = MagicMock()
    ctx.scenario_result.confidence = 0.7
    ctx.scenario_result.scenario_type = "rest"
    ctx.user_behavior_state = None
    ctx.selected_candidates = []
    return ctx


class TestAdaptiveScoringColdStart:
    """Verify cold start produces identical results to base scoring."""

    def test_empty_profile_delegates_to_base(self):
        base = ScoringService(success_rate=0.5)
        ctx = _make_context()
        candidates = [{"archetype_id": "cafe_retreat", "archetype_name_zh": "咖啡", "total_score": 10}]

        base_result = base.score_candidates(candidates, ctx)
        adaptive = AdaptiveScoringService(base_scoring=base, preference_profile=None)
        adaptive_result = adaptive.score_candidates(candidates, ctx)

        assert len(base_result) == len(adaptive_result)
        assert base_result[0].total_score == adaptive_result[0].total_score

    def test_empty_signals_profile_delegates_to_base(self):
        base = ScoringService(success_rate=0.5)
        ctx = _make_context()
        candidates = [{"archetype_id": "cafe_retreat", "archetype_name_zh": "咖啡", "total_score": 10}]

        base_result = base.score_candidates(candidates, ctx)
        profile = PreferenceProfile(user_id=1, signals=[])
        adaptive = AdaptiveScoringService(base_scoring=base, preference_profile=profile)
        adaptive_result = adaptive.score_candidates(candidates, ctx)

        assert base_result[0].total_score == adaptive_result[0].total_score


class TestAdaptiveScoringDimensions:
    """Test new scoring dimensions."""

    def test_preference_affinity_high_when_signal_matches(self):
        base = ScoringService(success_rate=0.5)
        ctx = _make_context()
        candidates = [{"archetype_id": "cafe_retreat", "archetype_name_zh": "咖啡", "total_score": 10}]

        profile = PreferenceProfile(user_id=1, signals=[
            _make_signal("indoor_affinity", 0.9, 0.8),
        ])
        adaptive = AdaptiveScoringService(
            base_scoring=base, preference_profile=profile,
            behavioral_state="activated",
        )
        result = adaptive.score_candidates(candidates, ctx)
        assert "preference_affinity" in result[0].components
        assert result[0].components["preference_affinity"] > 0.5

    def test_decision_friction_penalizes_with_high_hesitation(self):
        base = ScoringService(success_rate=0.5)
        ctx = _make_context()
        # 5 candidates to trigger friction
        candidates = [
            {"archetype_id": f"arch_{i}", "archetype_name_zh": f"类型{i}", "total_score": 10}
            for i in range(5)
        ]

        profile = PreferenceProfile(user_id=1, signals=[
            _make_signal("hesitation_tendency", 0.8, 0.8),
        ])
        adaptive = AdaptiveScoringService(
            base_scoring=base, preference_profile=profile,
        )
        result = adaptive.score_candidates(candidates, ctx)
        assert result[0].components["decision_friction"] < 0.0

    def test_recovery_compatibility_ignored_when_activated(self):
        base = ScoringService(success_rate=0.5)
        ctx = _make_context()
        candidates = [{"archetype_id": "cafe_retreat", "archetype_name_zh": "咖啡", "total_score": 10}]

        profile = PreferenceProfile(user_id=1, signals=[
            _make_signal("solitude_recovery", 0.9, 0.8),
        ])
        adaptive = AdaptiveScoringService(
            base_scoring=base, preference_profile=profile,
            behavioral_state="activated",
        )
        result = adaptive.score_candidates(candidates, ctx)
        assert result[0].components["recovery_compatibility"] == 0.5

    def test_adaptive_weights_persisted_in_metadata(self):
        base = ScoringService(success_rate=0.5)
        ctx = _make_context()
        candidates = [{"archetype_id": "cafe_retreat", "archetype_name_zh": "咖啡", "total_score": 10}]

        profile = PreferenceProfile(user_id=1, signals=[
            _make_signal("indoor_affinity", 0.9, 0.8),
        ])
        adaptive = AdaptiveScoringService(
            base_scoring=base, preference_profile=profile,
        )
        result = adaptive.score_candidates(candidates, ctx)
        assert "adaptive_weights" in result[0].components


class TestConfidenceGating:
    """Test that low-confidence signals are ignored."""

    def test_below_threshold_signal_ignored(self):
        base = ScoringService(success_rate=0.5)
        ctx = _make_context()
        candidates = [{"archetype_id": "cafe_retreat", "archetype_name_zh": "咖啡", "total_score": 10}]

        # Signal with confidence below threshold
        profile = PreferenceProfile(user_id=1, signals=[
            _make_signal("indoor_affinity", 0.9, 0.2),  # below 0.3
        ])
        adaptive = AdaptiveScoringService(
            base_scoring=base, preference_profile=profile,
        )
        result = adaptive.score_candidates(candidates, ctx)
        # Should be neutral (0.5) since signal is ignored
        assert result[0].components["preference_affinity"] == 0.5

    def test_above_threshold_signal_applies(self):
        base = ScoringService(success_rate=0.5)
        ctx = _make_context()
        candidates = [{"archetype_id": "cafe_retreat", "archetype_name_zh": "咖啡", "total_score": 10}]

        profile = PreferenceProfile(user_id=1, signals=[
            _make_signal("indoor_affinity", 0.9, 0.5),  # above 0.3
        ])
        adaptive = AdaptiveScoringService(
            base_scoring=base, preference_profile=profile,
        )
        result = adaptive.score_candidates(candidates, ctx)
        assert result[0].components["preference_affinity"] != 0.5
