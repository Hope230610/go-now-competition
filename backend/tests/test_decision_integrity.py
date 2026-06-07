"""Tests for decision integrity — regression tests for runtime-decision-integrity change.

Verifies:
- Scoring rerank actually executes (not silent bypass)
- Integrity aggregation correctness
- Full fallback detection
"""

from __future__ import annotations

import pytest

from app.spec.runtime.context import PipelineContext
from app.services.pipeline_adapter import build_decision_integrity
from app.services.scoring_service import ScoringService, ScoredCandidate


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_context(**fallback_overrides) -> PipelineContext:
    """Create a PipelineContext with controllable fallback_used."""
    ctx = PipelineContext(
        session_id=1,
        request_id="test",
        trace_id="test",
        user_input="test input",
    )
    # Default: all steps healthy
    defaults = {
        "emotion_analysis": False,
        "cognitive_resolution": False,
        "space_matching": False,
        "scenario": False,
        "recommendation": False,
        "motivation": False,
    }
    defaults.update(fallback_overrides)
    ctx.fallback_used = defaults
    return ctx


# ---------------------------------------------------------------------------
# Test 1: Scoring accepts ScoredArchetypeOutput (type mismatch fix)
# ---------------------------------------------------------------------------

class TestScoringTypeMismatch:
    """Verify scoring service handles normalized dict candidates correctly."""

    def test_scoring_accepts_dict_candidates(self):
        """score_candidates() should work with dict candidates (normalized from ScoredArchetypeOutput)."""
        service = ScoringService(success_rate=None)
        candidates = [
            {
                "archetype_id": "quiet_cafe",
                "archetype_name_zh": "安静咖啡馆",
                "total_score": 12,
                "tags": ["indoor", "calm"],
            },
            {
                "archetype_id": "park_walk",
                "archetype_name_zh": "公园散步",
                "total_score": 8,
                "tags": ["outdoor", "active"],
            },
        ]
        ctx = _make_context()
        scored = service.score_candidates(candidates=candidates, context=ctx)

        assert len(scored) == 2
        assert all(isinstance(s, ScoredCandidate) for s in scored)
        assert scored[0].total_score >= scored[1].total_score
        assert scored[0].archetype_id == "quiet_cafe"

    def test_scoring_produces_rerank_candidates(self):
        """Scored results should have archetype_id and components for rerank."""
        service = ScoringService(success_rate=None)
        candidates = [
            {
                "archetype_id": "cafe",
                "archetype_name_zh": "咖啡馆",
                "total_score": 10,
                "tags": [],
            },
        ]
        ctx = _make_context()
        scored = service.score_candidates(candidates=candidates, context=ctx)

        assert len(scored) == 1
        assert scored[0].archetype_id == "cafe"
        assert "emotion_match" in scored[0].components
        assert "total" in scored[0].components


# ---------------------------------------------------------------------------
# Test 2: Integrity aggregation correctness
# ---------------------------------------------------------------------------

class TestIntegrityAggregation:
    """Verify build_decision_integrity computes correct status from fallback_used."""

    def test_healthy_when_no_fallbacks(self):
        ctx = _make_context()
        integrity = build_decision_integrity(ctx)

        assert integrity.status == "healthy"
        assert integrity.fallback_count == 0
        assert integrity.degraded_steps == []

    def test_partial_degraded_with_one_fallback(self):
        ctx = _make_context(scoring=True)
        integrity = build_decision_integrity(ctx)

        assert integrity.status == "partial_degraded"
        assert integrity.fallback_count == 1
        assert "scoring" in integrity.degraded_steps

    def test_partial_degraded_with_multiple_fallbacks(self):
        ctx = _make_context(scoring=True, constraint_gate=True)
        integrity = build_decision_integrity(ctx)

        assert integrity.status == "partial_degraded"
        assert integrity.fallback_count == 2
        assert set(integrity.degraded_steps) == {"scoring", "constraint_gate"}

    def test_decision_source_llm_when_healthy(self):
        ctx = _make_context()
        integrity = build_decision_integrity(ctx)

        assert all(v == "llm" for v in integrity.decision_source.values())

    def test_decision_source_rule_when_fallback(self):
        ctx = _make_context(emotion_analysis=True)
        integrity = build_decision_integrity(ctx)

        assert integrity.decision_source["emotion_analysis"] == "rule"
        assert integrity.decision_source["scenario"] == "llm"


# ---------------------------------------------------------------------------
# Test 3: Full fallback detection
# ---------------------------------------------------------------------------

class TestFullFallbackDetection:
    """Verify full_degraded is triggered when all steps use fallback."""

    def test_full_degraded_when_all_fallback(self):
        ctx = _make_context(
            emotion_analysis=True,
            cognitive_resolution=True,
            space_matching=True,
            scenario=True,
            recommendation=True,
            motivation=True,
        )
        integrity = build_decision_integrity(ctx)

        assert integrity.status == "full_degraded"
        assert integrity.fallback_count == 6
        assert len(integrity.degraded_steps) == 6

    def test_full_degraded_all_source_are_rule(self):
        ctx = _make_context(
            emotion_analysis=True,
            cognitive_resolution=True,
            space_matching=True,
            scenario=True,
            recommendation=True,
            motivation=True,
        )
        integrity = build_decision_integrity(ctx)

        assert all(v == "rule" for v in integrity.decision_source.values())

    def test_scoring_source_none_when_skipped(self):
        """When scoring is skipped (no scoring service), source should be 'none'."""
        ctx = _make_context(scoring=True)
        ctx.rerank_applied = False
        integrity = build_decision_integrity(ctx)

        assert integrity.decision_source["scoring"] == "none"

    def test_empty_fallback_is_healthy(self):
        """Empty fallback_used dict should be healthy (no steps to degrade)."""
        ctx = PipelineContext(
            session_id=1, request_id="test", trace_id="test", user_input="test",
        )
        ctx.fallback_used = {}
        integrity = build_decision_integrity(ctx)

        assert integrity.status == "healthy"
        assert integrity.fallback_count == 0
