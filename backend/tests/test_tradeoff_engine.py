"""Tests for TradeoffEngine — gains/sacrifices, labels, explanation tone."""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from app.services.tradeoff_engine import TradeoffEngine


# ---------------------------------------------------------------------------
# Lightweight stand-in for ScoredRoute (avoids importing heavy dependencies)
# ---------------------------------------------------------------------------

@dataclass
class _FakeRoute:
    stops: list = field(default_factory=list)
    quality_score: float = 0.0
    final_score: float = 0.0
    dimension_scores: dict[str, float] = field(default_factory=dict)
    strategy_label: str = ""


def _make_route(dims: dict[str, float], final: float = 0.7) -> _FakeRoute:
    return _FakeRoute(dimension_scores=dims, final_score=final, quality_score=final)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def engine():
    return TradeoffEngine()


# Three routes with clearly differentiated dimension scores
@pytest.fixture
def differentiated_routes():
    """Route A: high emotion_fit, low time_cost
       Route B: low emotion_fit, high time_cost
       Route C: mid everything (baseline)
    """
    return [
        _make_route({
            "emotion_fit": 0.95, "preference_fit": 0.60,
            "ugc_fit": 0.50, "distance_cost": 0.40,
            "time_cost": 0.40, "novelty": 0.50,
            "crowd_risk": 0.50, "recovery_value": 0.85,
        }),
        _make_route({
            "emotion_fit": 0.50, "preference_fit": 0.50,
            "ugc_fit": 0.50, "distance_cost": 0.90,
            "time_cost": 0.90, "novelty": 0.50,
            "crowd_risk": 0.50, "recovery_value": 0.50,
        }),
        _make_route({
            "emotion_fit": 0.55, "preference_fit": 0.55,
            "ugc_fit": 0.55, "distance_cost": 0.55,
            "time_cost": 0.55, "novelty": 0.55,
            "crowd_risk": 0.55, "recovery_value": 0.55,
        }),
    ]


@pytest.fixture
def similar_routes():
    """Three routes with very close scores (< 0.10 spread on every dimension)."""
    base = {
        "emotion_fit": 0.60, "preference_fit": 0.55,
        "ugc_fit": 0.50, "distance_cost": 0.50,
        "time_cost": 0.50, "novelty": 0.50,
        "crowd_risk": 0.50, "recovery_value": 0.55,
    }
    return [
        _make_route(base),
        _make_route({k: v + 0.03 for k, v in base.items()}),
        _make_route({k: v - 0.03 for k, v in base.items()}),
    ]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_analyze_produces_gains_and_sacrifices(engine, differentiated_routes):
    """Routes with wide score spreads should produce non-empty gains/sacrifices."""
    results = engine.analyze(differentiated_routes)

    assert len(results) == 3

    # Route A (high emotion_fit) should have at least one gain
    route_a = results[0]
    assert len(route_a.gains) > 0
    # At least one gain should relate to a dimension where route A excels
    gain_dims = {g.dimension for g in route_a.gains}
    assert "emotion_fit" in gain_dims or "recovery_value" in gain_dims

    # Route A should have at least one sacrifice (its time_cost is low)
    assert len(route_a.sacrifices) > 0


def test_no_significant_difference(engine, similar_routes):
    """When all dimensions differ by < 0.10, no gains or sacrifices should appear."""
    results = engine.analyze(similar_routes)

    for result in results:
        assert result.gains == [], f"Expected no gains, got {result.gains}"
        assert result.sacrifices == [], f"Expected no sacrifices, got {result.sacrifices}"


def test_labels_not_duplicated(engine, differentiated_routes):
    """Each route must receive a unique route_label."""
    results = engine.analyze(differentiated_routes)
    labels = [r.route_label for r in results]

    assert len(labels) == len(set(labels)), f"Duplicate labels found: {labels}"
    # All labels should be non-empty
    assert all(label for label in labels), f"Empty label(s): {labels}"


def test_explanation_contains_gain_and_sacrifice(engine, differentiated_routes):
    """Explanation should be non-empty and mention at least the top gain or sacrifice."""
    results = engine.analyze(differentiated_routes)

    for result in results:
        assert result.explanation, "Explanation must not be empty"

        if result.gains:
            # Top gain label should appear in the explanation
            top_gain_label = result.gains[0].label
            assert top_gain_label in result.explanation

        if result.sacrifices:
            top_sacrifice_label = result.sacrifices[0].label
            assert top_sacrifice_label in result.explanation


def test_explanation_tone(engine, differentiated_routes):
    """Explanation must not contain preachy / prescriptive words."""
    preachy_words = ["必须", "应该", "一定要", "你需要", "最好"]

    results = engine.analyze(differentiated_routes)
    for result in results:
        for word in preachy_words:
            assert word not in result.explanation, (
                f"Preachy word '{word}' found in explanation: {result.explanation}"
            )
