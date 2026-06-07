"""Explainability Completeness Tests — Verify full reasoning chain in every output.

Phase 5.5 Task 21
"""

import pytest
from app.spec.core.registry import get_spec_registry
from app.spec.runtime.cognitive_resolver import CognitiveResolver
from app.spec.runtime.emotion_space_matcher import EmotionSpaceMatcher
from app.spec.runtime.explainability_builder import ExplainabilityBuilder
from app.spec.runtime.context import PipelineContext
from app.spec.compiler.schema_compiler import EmotionAnalysisOutput, SpaceMatchingOutput


@pytest.fixture(scope="module")
def registry():
    return get_spec_registry()


@pytest.fixture(scope="module")
def resolver(registry):
    return CognitiveResolver(registry)


@pytest.fixture(scope="module")
def matcher(registry):
    return EmotionSpaceMatcher(registry)


@pytest.fixture(scope="module")
def builder(registry):
    return ExplainabilityBuilder(registry)


def _make_context(resolver, matcher, emotion="fatigue", intensity=8):
    """Build a mock PipelineContext with all deterministic steps completed."""
    ctx = PipelineContext(session_id=1, request_id="test", trace_id="test", user_input="test")

    ctx.emotion_analysis = EmotionAnalysisOutput(
        primary_emotion=emotion, intensity=intensity, confidence=0.9,
        raw_labels_matched=[emotion], schema_version="v1",
    )

    resolution = resolver.resolve(emotion, intensity)
    ctx.cognitive_resolution = resolution

    space_result = matcher.match(resolution)

    from app.spec.compiler.schema_compiler import (
        SpaceRequirementsOutput, ScoredArchetypeOutput,
        DimensionScoreOutput, InvariantCheckOutput,
    )
    req_dict = space_result.space_requirements.as_dict()
    ctx.space_matching = SpaceMatchingOutput(
        space_requirements=SpaceRequirementsOutput(
            stimulation_range=req_dict.get("stimulation", []),
            social_pressure_range=req_dict.get("social_pressure", []),
            recovery_range=req_dict.get("recovery_alignment", []),
            decision_range=req_dict.get("decision_weight", []),
            physical_range=req_dict.get("physical_demand", []),
        ),
        ranked_archetypes=[
            ScoredArchetypeOutput(
                archetype_id=sa.archetype_id, archetype_name_zh=sa.archetype_name_zh,
                total_score=sa.total_score, tags=sa.tags,
                invariant_violated=sa.invariant_violated,
                dimension_scores=[DimensionScoreOutput(**ds.__dict__) for ds in sa.dimension_scores],
            ) for sa in space_result.ranked_archetypes
        ],
        matching_rules_applied=space_result.matching_rules_applied,
        invariant_checks=[InvariantCheckOutput(**ic.__dict__) for ic in space_result.invariant_checks],
    )

    return ctx


class TestExplainabilityCompleteness:
    """Every output must have a complete reasoning chain."""

    def test_trace_has_all_required_fields(self, resolver, matcher, builder):
        """Trace must contain emotion, cognitive_state, space_requirements, etc."""
        ctx = _make_context(resolver, matcher)
        trace = builder.build(ctx)

        assert trace.emotion is not None
        assert trace.cognitive_state is not None
        assert trace.space_requirements is not None
        assert trace.matching_rules is not None
        assert trace.archetype_match is not None
        assert trace.final_recommendation is not None
        assert trace.llm_role is not None

    def test_llm_role_is_narration_only(self, resolver, matcher, builder):
        """LLM must never be used for decision-making."""
        ctx = _make_context(resolver, matcher)
        trace = builder.build(ctx)
        assert trace.llm_role == "narration_only"

    def test_matching_rules_not_empty(self, resolver, matcher, builder):
        """Matching rules list must be non-empty."""
        ctx = _make_context(resolver, matcher)
        trace = builder.build(ctx)
        assert len(trace.matching_rules) > 0

    def test_cognitive_to_space_link(self, resolver, matcher, builder):
        """Space requirements must traceably derive from cognitive state."""
        ctx = _make_context(resolver, matcher, "fatigue", 8)
        trace = builder.build(ctx)

        # Fatigue@8 → depleted energy → should have calm stimulation range
        assert "calm" in trace.space_requirements.stimulation_range or \
               "quiet" in trace.space_requirements.stimulation_range

    def test_archetype_match_has_score(self, resolver, matcher, builder):
        """Best archetype match must have a positive score."""
        ctx = _make_context(resolver, matcher)
        trace = builder.build(ctx)
        assert trace.archetype_match.total_score > 0

    def test_invariant_checks_present(self, resolver, matcher):
        """Invariant checks should be recorded in space matching."""
        ctx = _make_context(resolver, matcher)
        assert len(ctx.space_matching.invariant_checks) > 0

    @pytest.mark.parametrize("emotion,intensity", [
        ("fatigue", 9),
        ("excitement", 5),
        ("loneliness", 7),
        ("boredom", 4),
    ])
    def test_trace_for_all_emotions(self, resolver, matcher, builder, emotion, intensity):
        """Trace must be complete for all emotion types."""
        ctx = _make_context(resolver, matcher, emotion, intensity)
        trace = builder.build(ctx)
        assert trace.llm_role == "narration_only"
        assert len(trace.matching_rules) == 5  # 5 mapping rules
