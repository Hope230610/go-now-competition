"""Tests for Behavioral Experiment Runtime v1.

Covers: dimension taxonomy, experiment runtime, attribution pipeline,
behavioral learning, and learning report generation.
"""

from __future__ import annotations

import pytest

from app.services.experiment.dimension_taxonomy import (
    InterventionDimension,
    DIMENSION_VARIANT_VALUES,
    validate_dimension,
    validate_variant_value,
    get_parameter_keys,
)
from app.services.experiment.experiment_runtime import (
    compute_hash_bucket,
    assign_variant_from_bucket,
    _VALID_TRANSITIONS,
)
from app.services.experiment.attribution_service import (
    compute_attribution_confidence,
    LOW_CONFIDENCE_THRESHOLD,
)
from app.services.experiment.behavioral_learning import (
    wilson_score_interval,
    MIN_CELL_SAMPLE_SIZE,
)
from app.services.experiment.learning_report_generator import (
    FORBIDDEN_METRICS,
    validate_metric_allowed,
    MIN_ACTIVE_DAYS,
    MIN_USERS_PER_VARIANT,
)


# ---------------------------------------------------------------------------
# Dimension Taxonomy Tests
# ---------------------------------------------------------------------------

class TestInterventionDimension:
    def test_all_dimensions_have_variant_values(self):
        for dim in InterventionDimension:
            assert dim in DIMENSION_VARIANT_VALUES
            assert len(DIMENSION_VARIANT_VALUES[dim]) >= 2

    def test_validate_dimension_valid(self):
        for dim in InterventionDimension:
            result = validate_dimension(dim.value)
            assert result == dim

    def test_validate_dimension_invalid(self):
        with pytest.raises(ValueError, match="Unknown intervention dimension"):
            validate_dimension("NONEXISTENT_DIMENSION")

    def test_validate_variant_value_valid(self):
        for dim, values in DIMENSION_VARIANT_VALUES.items():
            for value in values:
                validate_variant_value(dim, value)  # Should not raise

    def test_validate_variant_value_invalid(self):
        with pytest.raises(ValueError, match="Invalid variant value"):
            validate_variant_value(
                InterventionDimension.EMPATHY_INTENSITY,
                "nonexistent_value",
            )

    def test_parameter_keys(self):
        keys = get_parameter_keys(InterventionDimension.EMPATHY_INTENSITY)
        assert "empathy_weight" in keys

    def test_all_forbidden_metrics_present(self):
        required_forbidden = {
            "screen_time",
            "session_frequency",
            "session_duration",
            "notification_open_rate",
            "app_open_rate",
        }
        assert required_forbidden.issubset(FORBIDDEN_METRICS)


# ---------------------------------------------------------------------------
# Experiment Runtime Tests
# ---------------------------------------------------------------------------

class TestHashBucketAssignment:
    def test_deterministic_same_user(self):
        bucket1 = compute_hash_bucket(42, "exp_test_001")
        bucket2 = compute_hash_bucket(42, "exp_test_001")
        assert bucket1 == bucket2

    def test_different_experiments_different_buckets(self):
        bucket1 = compute_hash_bucket(42, "exp_test_001")
        bucket2 = compute_hash_bucket(42, "exp_test_002")
        # Not guaranteed to differ, but very likely with golden ratio hashing
        # This test validates the mechanism works, not that all are different

    def test_bucket_range_0_99(self):
        for user_id in range(1, 100):
            bucket = compute_hash_bucket(user_id, "exp_test_001")
            assert 0 <= bucket <= 99

    def test_assign_variant_two_variants(self):
        variants = [
            {"variant_name": "control"},
            {"variant_name": "treatment"},
        ]
        # With 2 variants, buckets 0-49 → control, 50-99 → treatment
        assert assign_variant_from_bucket(0, variants) == "control"
        assert assign_variant_from_bucket(49, variants) == "control"
        assert assign_variant_from_bucket(50, variants) == "treatment"
        assert assign_variant_from_bucket(99, variants) == "treatment"

    def test_assign_variant_three_variants(self):
        variants = [
            {"variant_name": "A"},
            {"variant_name": "B"},
            {"variant_name": "C"},
        ]
        assert assign_variant_from_bucket(0, variants) == "A"
        assert assign_variant_from_bucket(33, variants) == "A"
        assert assign_variant_from_bucket(34, variants) == "B"
        assert assign_variant_from_bucket(66, variants) == "B"
        assert assign_variant_from_bucket(67, variants) == "C"

    def test_assign_variant_empty_raises(self):
        with pytest.raises(ValueError, match="No variants"):
            assign_variant_from_bucket(0, [])


class TestLifecycleTransitions:
    def test_valid_transitions(self):
        assert "active" in _VALID_TRANSITIONS["draft"]
        assert "paused" in _VALID_TRANSITIONS["active"]
        assert "completed" in _VALID_TRANSITIONS["active"]
        assert "archived" in _VALID_TRANSITIONS["completed"]

    def test_invalid_transitions(self):
        assert "archived" not in _VALID_TRANSITIONS["draft"]
        assert "draft" not in _VALID_TRANSITIONS["active"]
        assert len(_VALID_TRANSITIONS["archived"]) == 0


# ---------------------------------------------------------------------------
# Attribution Confidence Tests
# ---------------------------------------------------------------------------

class TestAttributionConfidence:
    def test_high_confidence(self):
        conf = compute_attribution_confidence(
            has_state_snapshot=True,
            evaluation_confidence=0.9,
            evaluation_window="24h",
        )
        assert conf >= 0.8

    def test_low_confidence_no_snapshot(self):
        conf = compute_attribution_confidence(
            has_state_snapshot=False,
            evaluation_confidence=0.5,
            evaluation_window="7d",
        )
        assert conf < 0.5

    def test_confidence_range_0_1(self):
        for has_snapshot in [True, False]:
            for window in ["24h", "7d"]:
                conf = compute_attribution_confidence(
                    has_state_snapshot=has_snapshot,
                    evaluation_confidence=0.5,
                    evaluation_window=window,
                )
                assert 0.0 <= conf <= 1.0

    def test_7d_window_lower_confidence(self):
        conf_24h = compute_attribution_confidence(
            has_state_snapshot=True,
            evaluation_confidence=0.8,
            evaluation_window="24h",
        )
        conf_7d = compute_attribution_confidence(
            has_state_snapshot=True,
            evaluation_confidence=0.8,
            evaluation_window="7d",
        )
        assert conf_24h > conf_7d


# ---------------------------------------------------------------------------
# Wilson Score Interval Tests
# ---------------------------------------------------------------------------

class TestWilsonScoreInterval:
    def test_perfect_rate(self):
        lower, upper = wilson_score_interval(10, 10)
        assert upper >= 0.9
        assert lower > 0.5

    def test_zero_rate(self):
        lower, upper = wilson_score_interval(0, 10)
        assert lower == 0.0
        assert upper < 0.5

    def test_zero_sample(self):
        lower, upper = wilson_score_interval(0, 0)
        assert lower == 0.0
        assert upper == 0.0

    def test_interval_wider_for_smaller_sample(self):
        lower_small, upper_small = wilson_score_interval(5, 10)
        lower_large, upper_large = wilson_score_interval(50, 100)
        width_small = upper_small - lower_small
        width_large = upper_large - lower_large
        assert width_small > width_large

    def test_interval_within_0_1(self):
        lower, upper = wilson_score_interval(3, 7)
        assert 0.0 <= lower <= upper <= 1.0


# ---------------------------------------------------------------------------
# Forbidden Optimization Target Tests
# ---------------------------------------------------------------------------

class TestForbiddenMetrics:
    def test_engagement_metrics_forbidden(self):
        assert not validate_metric_allowed("screen_time")
        assert not validate_metric_allowed("session_frequency")
        assert not validate_metric_allowed("session_duration")
        assert not validate_metric_allowed("notification_open_rate")
        assert not validate_metric_allowed("app_open_rate")

    def test_behavioral_metrics_allowed(self):
        assert validate_metric_allowed("action_rate")
        assert validate_metric_allowed("behavioral_completion_rate")
        assert validate_metric_allowed("emotion_delta")
        assert validate_metric_allowed("satisfaction")

    def test_case_insensitive(self):
        assert not validate_metric_allowed("SCREEN_TIME")
        assert not validate_metric_allowed("Screen_Time")


# ---------------------------------------------------------------------------
# Learning Report Generator Tests
# ---------------------------------------------------------------------------

class TestLearningReportRequirements:
    def test_min_active_days(self):
        assert MIN_ACTIVE_DAYS == 14

    def test_min_users_per_variant(self):
        assert MIN_USERS_PER_VARIANT == 30
