"""Matching Stability Tests — Verify archetype ranking is stable and non-random.

Phase 5.5 Task 22
"""

import pytest
from app.spec.core.registry import get_spec_registry
from app.spec.runtime.cognitive_resolver import CognitiveResolver
from app.spec.runtime.emotion_space_matcher import EmotionSpaceMatcher


@pytest.fixture(scope="module")
def registry():
    return get_spec_registry()


@pytest.fixture(scope="module")
def resolver(registry):
    return CognitiveResolver(registry)


@pytest.fixture(scope="module")
def matcher(registry):
    return EmotionSpaceMatcher(registry)


class TestMatchingStability:
    """Archetype ranking must be stable and deterministic."""

    def test_ranking_stability(self, resolver, matcher):
        """Same input 50x → same ranked order."""
        resolution = resolver.resolve("fatigue", 7)
        results = [matcher.match(resolution) for _ in range(50)]

        for r in results[1:]:
            order1 = [sa.archetype_id for sa in r.ranked_archetypes]
            order2 = [sa.archetype_id for sa in results[0].ranked_archetypes]
            assert order1 == order2, "Ranking order changed between calls"

    def test_top_match_never_violates_invariant(self, resolver, matcher):
        """Top-scoring archetype must never violate an invariant."""
        emotions = [
            ("fatigue", 9), ("fatigue", 3),
            ("stress", 7), ("stress", 2),
            ("boredom", 8), ("boredom", 2),
            ("sadness", 9), ("sadness", 2),
            ("excitement", 8), ("excitement", 2),
            ("loneliness", 7), ("loneliness", 2),
            ("restlessness", 8), ("restlessness", 2),
        ]
        for emotion, intensity in emotions:
            resolution = resolver.resolve(emotion, intensity)
            result = matcher.match(resolution)
            best = result.best_match
            assert best is not None, f"No best match for {emotion}@{intensity}"
            assert not best.invariant_violated, (
                f"Best match {best.archetype_id} violates invariant for {emotion}@{intensity}"
            )

    def test_archetype_scores_are_integers(self, resolver, matcher):
        """All scores must be integers (no floating point)."""
        for emotion in ["fatigue", "stress", "boredom", "sadness", "excitement", "loneliness", "restlessness"]:
            resolution = resolver.resolve(emotion, 5)
            result = matcher.match(resolution)
            for sa in result.ranked_archetypes:
                assert isinstance(sa.total_score, int), (
                    f"Score for {sa.archetype_id} is {type(sa.total_score)}, expected int"
                )

    def test_all_archetypes_scored(self, resolver, matcher):
        """Every archetype must get a score (no None/skip)."""
        resolution = resolver.resolve("fatigue", 5)
        result = matcher.match(resolution)
        assert len(result.ranked_archetypes) == 6
        for sa in result.ranked_archetypes:
            assert sa.archetype_id is not None
            assert isinstance(sa.total_score, int)

    def test_scores_are_bounded(self, resolver, matcher):
        """Scores should be within reasonable bounds."""
        resolution = resolver.resolve("fatigue", 5)
        result = matcher.match(resolution)
        for sa in result.ranked_archetypes:
            # 5 dimensions * (-3 to +2) = -15 to +10, or -999 for violation
            assert sa.total_score >= -999
            assert sa.total_score <= 10

    def test_invariant_violated_archetypes_have_lowest_scores(self, resolver, matcher):
        """Archetypes with invariant violations must have lower scores than non-violating ones."""
        resolution = resolver.resolve("fatigue", 9)
        result = matcher.match(resolution)

        violated_scores = [sa.total_score for sa in result.ranked_archetypes if sa.invariant_violated]
        non_violated_scores = [sa.total_score for sa in result.ranked_archetypes if not sa.invariant_violated]

        if violated_scores and non_violated_scores:
            assert max(violated_scores) < min(non_violated_scores)
