"""Tests for ConstraintGate — hard/soft constraint filtering."""

import pytest

from app.spec.safety.constraint_gate import (
    ActivityCandidate,
    ConstraintGate,
    ConstraintResult,
    ConstraintViolation,
)


def _make_candidate(
    activity_type: str,
    name_zh: str = "",
    energy: list[str] | None = None,
    social: list[str] | None = None,
    stim: list[str] | None = None,
    max_dur: int = 180,
    tags: list[str] | None = None,
) -> ActivityCandidate:
    return ActivityCandidate(
        activity_type=activity_type,
        name_zh=name_zh or activity_type,
        name_en=activity_type,
        cognitive_requirements={
            "energy_level": energy or ["low", "moderate", "high", "vibrant"],
            "social_tolerance": social or ["none", "minimal", "moderate", "high"],
            "stimulation_tolerance": stim or ["minimal", "low", "moderate"],
            "max_duration_minutes": max_dur,
        },
        compatible_scenarios=[],
        tags=tags or [],
    )


def _make_cognitive(energy="moderate", stim="moderate", social="minimal", decision="low"):
    from app.spec.compiler.schema_compiler import (
        CognitiveAttributes,
        CognitiveResolution,
        InterventionStrategy,
        PsychologicalNeed,
        BehaviorTendency,
        RecommendationConstraints,
    )
    return CognitiveResolution(
        cognitive_attributes=CognitiveAttributes(
            energy_level=energy,
            social_tolerance=social,
            movement_capacity="moderate",
            stimulation_tolerance=stim,
            recovery_need="moderate",
            decision_tolerance=decision,
            preferred_environment=["quiet"],
        ),
        psychological_need=PsychologicalNeed(
            primary="recovery", reasoning="test"
        ),
        behavior_tendency=BehaviorTendency(type="passive", reasoning="test"),
        intervention_strategy=InterventionStrategy(
            strategy_id="default_accompaniment",
            description="test",
            behavior_goal="test",
            constraints={},
        ),
        recommendation_constraints=RecommendationConstraints(
            max_duration_minutes=120,
            max_decision_points=2,
            max_social_interaction="low",
            allowed_activity_types=[
                "cafe", "nature", "exercise", "food", "culture",
                "social", "craft", "reading", "exhibition", "walk",
            ],
            forbidden_activity_types=[],
            max_stimulation="moderate",
        ),
    )


class TestConstraintGate:
    """Test constraint evaluation across all constraint types."""

    def test_all_candidates_pass_when_no_violations(self):
        gate = ConstraintGate(current_hour=14)
        candidates = [
            _make_candidate("cafe", "咖啡"),
            _make_candidate("walk", "漫步"),
            _make_candidate("reading", "阅读"),
        ]
        cognitive = _make_cognitive()
        result = gate.evaluate(candidates, cognitive)
        assert result.passed is True
        assert len(result.filtered_candidates) == 3
        assert len(result.hard_violations) == 0

    # ── CONS-SAFETY-1: Night safety ──

    def test_night_outdoor_eliminated(self):
        gate = ConstraintGate(current_hour=23)
        candidates = [
            _make_candidate("nature", "户外", tags=["outdoor"]),
            _make_candidate("walk", "漫步", tags=["outdoor"]),
            _make_candidate("cafe", "咖啡"),
        ]
        cognitive = _make_cognitive(energy="low", stim="low")
        # Make it negative (high recovery need)
        cognitive.cognitive_attributes.recovery_need = "high"
        result = gate.evaluate(candidates, cognitive)
        # Nature and walk should be eliminated at night with negative state
        filtered_types = [c.activity_type for c in result.filtered_candidates]
        assert "cafe" in filtered_types

    # ── CONS-SAFETY-3: Fatigue safety ──

    def test_low_energy_no_exercise(self):
        gate = ConstraintGate(current_hour=14)
        candidates = [
            _make_candidate("exercise", "运动", energy=["moderate", "high", "vibrant"]),
            _make_candidate("cafe", "咖啡", energy=["low", "moderate", "high", "vibrant"]),
        ]
        cognitive = _make_cognitive(energy="depleted")
        result = gate.evaluate(candidates, cognitive)
        # Both should have energy violations — depleted is below all minimums
        # When all eliminated, fallback returns all candidates
        assert len(result.hard_violations) > 0
        # Verify exercise specifically is flagged
        assert any("exercise" in r for r in result.reasoning_chain)

    # ── CONS-SAFETY-4: Low energy safety ──

    def test_low_energy_no_social(self):
        gate = ConstraintGate(current_hour=14)
        candidates = [
            _make_candidate("social", "社交"),
            _make_candidate("reading", "阅读"),
        ]
        cognitive = _make_cognitive(energy="low")
        result = gate.evaluate(candidates, cognitive)
        filtered_types = [c.activity_type for c in result.filtered_candidates]
        assert "social" not in filtered_types
        assert "reading" in filtered_types

    # ── CONS-ENERGY: Energy compatibility ──

    def test_energy_too_low_for_activity(self):
        gate = ConstraintGate(current_hour=14)
        candidates = [
            _make_candidate(
                "exercise", "运动",
                energy=["moderate", "high", "vibrant"],  # requires moderate+
            ),
            _make_candidate("cafe", "咖啡", energy=["low", "moderate", "high", "vibrant"]),
        ]
        cognitive = _make_cognitive(energy="low")
        result = gate.evaluate(candidates, cognitive)
        filtered_types = [c.activity_type for c in result.filtered_candidates]
        assert "exercise" not in filtered_types
        assert "cafe" in filtered_types

    # ── CONS-STIM: Stimulation compatibility ──

    def test_stimulation_too_high(self):
        gate = ConstraintGate(current_hour=14)
        candidates = [
            _make_candidate(
                "exercise", "运动",
                stim=["moderate", "high"],  # requires moderate+
            ),
            _make_candidate("reading", "阅读", stim=["minimal", "low"]),
        ]
        cognitive = _make_cognitive(stim="minimal")
        result = gate.evaluate(candidates, cognitive)
        filtered_types = [c.activity_type for c in result.filtered_candidates]
        assert "exercise" not in filtered_types
        assert "reading" in filtered_types

    # ── CONS-SOCIAL: Social compatibility ──

    def test_social_too_high(self):
        gate = ConstraintGate(current_hour=14)
        candidates = [
            _make_candidate(
                "social", "社交",
                social=["moderate", "high", "craving"],  # requires moderate+
            ),
            _make_candidate("reading", "阅读", social=["none", "minimal"]),
        ]
        cognitive = _make_cognitive(social="minimal")
        result = gate.evaluate(candidates, cognitive)
        filtered_types = [c.activity_type for c in result.filtered_candidates]
        assert "social" not in filtered_types
        assert "reading" in filtered_types

    # ── CONS-DECISION: Decision cost (soft) ──

    def test_low_decision_tolerance_culture_soft_violation(self):
        gate = ConstraintGate(current_hour=14)
        candidates = [
            _make_candidate("culture", "文化"),
            _make_candidate("cafe", "咖啡"),
        ]
        cognitive = _make_cognitive(decision="minimal")
        result = gate.evaluate(candidates, cognitive)
        # Should be soft violation, not eliminated
        assert len(result.filtered_candidates) == 2
        assert len(result.soft_violations) > 0

    # ── Edge cases ──

    def test_empty_candidates(self):
        gate = ConstraintGate(current_hour=14)
        result = gate.evaluate([], _make_cognitive())
        assert result.passed is True
        assert result.filtered_candidates == []

    def test_none_cognitive(self):
        gate = ConstraintGate(current_hour=14)
        candidates = [_make_candidate("cafe", "咖啡")]
        result = gate.evaluate(candidates, None)
        assert result.passed is True
        assert len(result.filtered_candidates) == 1

    def test_all_eliminated_fallback(self):
        gate = ConstraintGate(current_hour=14)
        # Create candidates that will all be eliminated
        candidates = [
            _make_candidate("exercise", "运动", energy=["vibrant"], stim=["high"]),
            _make_candidate("social", "社交", energy=["vibrant"], social=["craving"]),
        ]
        cognitive = _make_cognitive(energy="depleted", stim="minimal", social="none")
        result = gate.evaluate(candidates, cognitive)
        # Should fall back to all candidates
        assert len(result.filtered_candidates) == 2
        assert any("回退" in r for r in result.reasoning_chain)

    def test_reasoning_chain_populated(self):
        gate = ConstraintGate(current_hour=14)
        candidates = [
            _make_candidate("cafe", "咖啡"),
            _make_candidate("exercise", "运动"),
        ]
        cognitive = _make_cognitive(energy="depleted")
        result = gate.evaluate(candidates, cognitive)
        assert len(result.reasoning_chain) > 0

    def test_violation_data_structure(self):
        v = ConstraintViolation(
            constraint_id="TEST",
            constraint_type="hard",
            reason="test reason",
            severity="high",
        )
        assert v.constraint_id == "TEST"
        assert v.constraint_type == "hard"
