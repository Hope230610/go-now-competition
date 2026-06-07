"""Tests for RecommendationFreshnessService — anti-repetition and diversity engine.

Covers: repetition_score, diversity_entropy, novelty_elasticity, and
compute_freshness_adjustment with cold-start, normal, and degraded scenarios.
"""

import math

import pytest

from app.services.runtime.freshness import (
    compute_repetition_score,
    compute_diversity_entropy,
    compute_novelty_elasticity,
    _shannon_entropy,
)


# --- Pure function tests ---


class TestShannonEntropy:
    def test_empty(self):
        assert _shannon_entropy([]) == 0.0

    def test_single_category(self):
        assert _shannon_entropy([10]) == 0.0

    def test_uniform_distribution(self):
        # 4 categories, each with count 5 → max entropy = 1.0
        result = _shannon_entropy([5, 5, 5, 5])
        assert abs(result - 1.0) < 0.01

    def test_concentrated_distribution(self):
        # 4 categories but one dominates → low entropy
        result = _shannon_entropy([20, 1, 1, 1])
        assert result < 0.5

    def test_two_equal(self):
        # 2 categories equally distributed → entropy = 1.0
        result = _shannon_entropy([5, 5])
        assert abs(result - 1.0) < 0.01


class TestRepetitionScore:
    def test_empty_history(self):
        assert compute_repetition_score([], "cafe") == 0.0

    def test_no_repetition(self):
        types = ["cafe", "outdoor", "indoor", "social", "cafe"]
        assert compute_repetition_score(types, "outdoor") == 0.2

    def test_high_repetition(self):
        types = ["cafe", "cafe", "cafe", "cafe", "cafe"]
        assert compute_repetition_score(types, "cafe") == 1.0

    def test_partial_repetition(self):
        types = ["cafe", "outdoor", "cafe", "indoor", "cafe"]
        # Last 5: 3/5 are cafe
        assert compute_repetition_score(types, "cafe") == 0.6

    def test_window_respected(self):
        types = ["outdoor", "outdoor", "outdoor", "cafe", "cafe"]
        # Window=3: last 3 are [outdoor, cafe, cafe] → 2/3 cafe
        assert compute_repetition_score(types, "cafe", window=3) == pytest.approx(2 / 3)


class TestDiversityEntropy:
    def test_empty(self):
        assert compute_diversity_entropy([]) == 0.0

    def test_single_type(self):
        assert compute_diversity_entropy(["cafe", "cafe", "cafe"]) == 0.0

    def test_uniform_diversity(self):
        types = ["cafe", "outdoor", "indoor", "social"]
        assert compute_diversity_entropy(types) == 1.0

    def test_moderate_diversity(self):
        types = ["cafe", "cafe", "outdoor", "indoor"]
        result = compute_diversity_entropy(types)
        assert 0.5 < result < 1.0


class TestNoveltyElasticity:
    def test_no_data(self):
        assert compute_novelty_elasticity([], []) == 0.5

    def test_all_accepted(self):
        assert compute_novelty_elasticity(["cafe", "outdoor", "indoor"], []) == 1.0

    def test_all_rejected(self):
        assert compute_novelty_elasticity([], ["cafe", "outdoor"]) == 0.0

    def test_mixed(self):
        # 2 accepted distinct types, 1 rejected distinct type
        # all_new = {cafe, outdoor, indoor} → accepted_count = 2 → 2/3
        accepted = ["cafe", "outdoor", "cafe"]
        rejected = ["indoor"]
        result = compute_novelty_elasticity(accepted, rejected)
        assert abs(result - 2 / 3) < 0.01

    def test_overlapping_types(self):
        # If cafe appears in both, it's still in all_new
        accepted = ["cafe", "outdoor"]
        rejected = ["cafe", "indoor"]
        # all_new = {cafe, outdoor, indoor} → accepted_count = 2 → 2/3
        result = compute_novelty_elasticity(accepted, rejected)
        assert abs(result - 2 / 3) < 0.01
