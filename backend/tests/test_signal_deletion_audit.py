"""Tests for Signal Deletion and Audit Trail.

Phase 3.2: Adaptive Behavioral Runtime

Tests that:
- Signal deletion reverts to cold-start behavior
- Adaptive weight metadata is persisted in scoring output
- Policy decisions include signal references in reasoning
"""

import pytest
from unittest.mock import MagicMock

from app.schemas.preferences import PreferenceProfile, PreferenceSignalRead
from app.services.scoring_service import ScoringService, AdaptiveScoringService
from app.services.preferences.preference_profile import PreferenceProfileBuilder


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


class TestSignalDeletion:
    """Verify deletion reverts to cold-start behavior."""

    def test_empty_profile_produces_same_as_base_scoring(self):
        """After deletion, profile is empty → scoring falls back to base."""
        base = ScoringService(success_rate=0.5)
        ctx = _make_context()
        candidates = [{"archetype_id": "cafe_retreat", "archetype_name_zh": "咖啡", "total_score": 10}]

        base_result = base.score_candidates(candidates, ctx)

        # Simulate deleted profile (empty)
        deleted_profile = PreferenceProfile(user_id=1, signals=[])
        adaptive = AdaptiveScoringService(
            base_scoring=base, preference_profile=deleted_profile,
        )
        deleted_result = adaptive.score_candidates(candidates, ctx)

        assert base_result[0].total_score == deleted_result[0].total_score

    def test_profile_builder_returns_empty_after_clear(self):
        """ProfileBuilder with no signals returns empty profile."""
        builder = PreferenceProfileBuilder()
        profile = builder.build(user_id=1, signals=[])
        assert len(profile.signals) == 0
        assert profile.user_id == 1


class TestAuditTrail:
    """Verify adaptive weight metadata is persisted."""

    def test_adaptive_weights_in_metadata(self):
        """Scoring metadata includes adaptive_weights when profile is active."""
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
        weights = result[0].components["adaptive_weights"]
        assert isinstance(weights, dict)
        # Weights should sum approximately to 1.0 (base weights normalized)
        base_weight_sum = sum(weights.get(k, 0) for k in WEIGHTS if k in weights)
        assert 0.8 < base_weight_sum < 1.2  # reasonable range

    def test_cold_start_no_adaptive_weights_key(self):
        """Cold start (no profile) should not include adaptive_weights."""
        base = ScoringService(success_rate=0.5)
        ctx = _make_context()
        candidates = [{"archetype_id": "cafe_retreat", "archetype_name_zh": "咖啡", "total_score": 10}]

        result = base.score_candidates(candidates, ctx)
        assert "adaptive_weights" not in result[0].components


# Need WEIGHTS import for the assertion
from app.services.scoring_service import WEIGHTS
