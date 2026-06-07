"""Tests for upgraded ScoringService (P3.1) — new scoring formula.

Covers: cold-start, warm, and degraded scenarios with behavioral_freshness,
diversity_recovery, novelty_elasticity, repetition_penalty, and fatigue_risk.
"""

import pytest
from dataclasses import dataclass, field
from unittest.mock import MagicMock

from app.services.scoring_service import (
    ScoringService,
    ScoredCandidate,
    WEIGHTS,
    BEHAVIORAL_FRESHNESS_MAX,
    REPETITION_PENALTY_MAX,
    FATIGUE_RISK_MAX,
)
from app.spec.runtime.context import PipelineContext


@dataclass
class FakeFreshness:
    repetition_penalty: float = 0.0
    diversity_boost: float = 0.0
    novelty_weight: float = 0.0
    freshness_score: float = 0.8
    repetition_score: float = 0.0
    diversity_entropy: float = 0.5
    novelty_elasticity: float = 0.5


@dataclass
class FakeBehaviorState:
    current_state: str = "resistant"
    momentum: float = 0.0
    resistance_level: float = 0.5
    activation_capacity: float = 0.5
    fatigue_level: float = 0.0
    success_signal: float = 0.5


def _make_context(**kwargs) -> PipelineContext:
    ctx = PipelineContext(
        session_id=1,
        request_id="test",
        trace_id="test",
        user_input="test",
        user_id=1,
    )
    for k, v in kwargs.items():
        setattr(ctx, k, v)
    return ctx


def _make_candidates() -> list[dict]:
    return [
        {"archetype_id": "cafe_retreat", "archetype_name_zh": "咖啡馆", "total_score": 10},
        {"archetype_id": "nature_escape", "archetype_name_zh": "自然", "total_score": 8},
        {"archetype_id": "creative_space", "archetype_name_zh": "创意空间", "total_score": 6},
    ]


class TestScoringWeights:
    def test_positive_weights_sum(self):
        # Positive weights sum to 0.95; subtractive terms (repetition_penalty,
        # fatigue_risk) are applied separately and can bring score below this.
        total = sum(WEIGHTS.values())
        assert abs(total - 0.95) < 0.01

    def test_expected_keys(self):
        expected = {
            "emotion_match", "scenario_fit", "behavioral_freshness",
            "diversity_recovery", "novelty_elasticity", "context_relevance",
        }
        assert set(WEIGHTS.keys()) == expected


class TestColdStartScoring:
    """No feedback history, no freshness adjustment."""

    def test_cold_start_with_no_data(self):
        service = ScoringService()
        ctx = _make_context()
        candidates = _make_candidates()

        scored = service.score_candidates(candidates, ctx)

        assert len(scored) == 3
        # All scores should be non-negative
        for s in scored:
            assert s.total_score >= 0.0

    def test_cold_start_components(self):
        service = ScoringService()
        ctx = _make_context()
        candidates = _make_candidates()[:1]

        scored = service.score_candidates(candidates, ctx)
        components = scored[0].components

        assert "behavioral_freshness" in components
        assert "diversity_recovery" in components
        assert "novelty_elasticity" in components
        assert "repetition_penalty" in components
        assert "fatigue_risk" in components
        assert components["repetition_penalty"] == 0.0
        assert components["fatigue_risk"] == 0.0


class TestWarmScoring:
    """With feedback history and freshness adjustment."""

    def test_freshness_penalty_applied(self):
        freshness = FakeFreshness(repetition_penalty=0.12)
        service = ScoringService(freshness_adjustment=freshness)
        ctx = _make_context()
        candidates = _make_candidates()

        scored = service.score_candidates(candidates, ctx)

        for s in scored:
            assert s.components["repetition_penalty"] == 0.12
            assert s.total_score >= 0.0

    def test_diversity_boost_from_freshness(self):
        freshness = FakeFreshness(diversity_entropy=0.8, novelty_elasticity=0.7)
        service = ScoringService(freshness_adjustment=freshness)
        ctx = _make_context()
        candidates = _make_candidates()

        scored = service.score_candidates(candidates, ctx)

        # High diversity + novelty should give good freshness scores
        for s in scored:
            assert s.components["behavioral_freshness"] > 0.0
            assert s.components["novelty_elasticity"] > 0.0

    def test_place_type_success_used(self):
        service = ScoringService(
            place_type_success={"indoor": 0.8, "outdoor": 0.6},
        )
        ctx = _make_context()
        candidates = _make_candidates()

        scored = service.score_candidates(candidates, ctx)
        # Verify scoring completed without error
        assert len(scored) == 3


class TestDegradedScoring:
    """Fatigue and high repetition scenarios."""

    def test_fatigue_risk_applied(self):
        state = FakeBehaviorState(fatigue_level=0.8)
        ctx = _make_context(user_behavior_state=state)
        service = ScoringService()
        candidates = _make_candidates()

        scored = service.score_candidates(candidates, ctx)

        for s in scored:
            assert s.components["fatigue_risk"] > 0.0
            assert s.components["fatigue_risk"] <= FATIGUE_RISK_MAX

    def test_no_fatigue_when_low(self):
        state = FakeBehaviorState(fatigue_level=0.3)
        ctx = _make_context(user_behavior_state=state)
        service = ScoringService()
        candidates = _make_candidates()

        scored = service.score_candidates(candidates, ctx)

        for s in scored:
            assert s.components["fatigue_risk"] == 0.0

    def test_combined_penalty_and_fatigue(self):
        freshness = FakeFreshness(repetition_penalty=0.10)
        state = FakeBehaviorState(fatigue_level=0.9)
        ctx = _make_context(user_behavior_state=state)
        service = ScoringService(freshness_adjustment=freshness)
        candidates = _make_candidates()

        scored = service.score_candidates(candidates, ctx)

        for s in scored:
            assert s.components["repetition_penalty"] == 0.10
            assert s.components["fatigue_risk"] > 0.0
            # Score should still be non-negative
            assert s.total_score >= 0.0


class TestScoringOutput:
    def test_scores_sorted_descending(self):
        service = ScoringService()
        ctx = _make_context()
        candidates = _make_candidates()

        scored = service.score_candidates(candidates, ctx)

        scores = [s.total_score for s in scored]
        assert scores == sorted(scores, reverse=True)

    def test_components_include_all_fields(self):
        service = ScoringService()
        ctx = _make_context()
        candidates = _make_candidates()[:1]

        scored = service.score_candidates(candidates, ctx)
        components = scored[0].components

        expected_keys = {
            "emotion_match", "scenario_fit", "behavioral_freshness",
            "diversity_recovery", "novelty_elasticity", "context_relevance",
            "repetition_penalty", "fatigue_risk", "total",
        }
        assert set(components.keys()) == expected_keys
