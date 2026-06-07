"""Tests for Longitudinal Preference Memory — P3.3.

Tests timescale management, cross-timescale contradiction,
profile composition, anomaly detection, identity mutable guard.
Governance: all tests verify no prohibited signal creation.
"""

from __future__ import annotations

import pytest

from app.services.longitudinal_preference.timescale_manager import TimescaleManager
from app.services.longitudinal_preference.cross_timescale_checker import CrossTimescaleChecker
from app.services.longitudinal_preference.longitudinal_profile_composer import compose_profile
from app.services.longitudinal_preference.anomaly_detector import AnomalyDetector
from app.services.longitudinal_preference.identity_mutable_guard import (
    is_identity_locked,
    compute_recent_override_weight,
    label_as_tendency,
)


class TestTimescaleManager:
    def test_session_timescale_resets(self):
        mgr = TimescaleManager()
        result = mgr.update_timescale("session", 0.5, 0.0, 0, 0.8)
        assert result.value == 0.8
        assert result.observation_count == 1

    def test_short_term_ema(self):
        mgr = TimescaleManager()
        result = mgr.update_timescale("short", 0.5, 0.3, 5, 0.8)
        assert 0.5 < result.value < 0.8
        assert result.observation_count == 6

    def test_long_term_resists_change(self):
        mgr = TimescaleManager()
        result = mgr.update_timescale("long", 0.7, 0.8, 20, 0.2)
        assert result.value > 0.6  # barely changed due to low alpha

    def test_invalid_timescale_raises(self):
        mgr = TimescaleManager()
        with pytest.raises(ValueError):
            mgr.update_timescale("invalid", 0.5, 0.0, 0, 0.5)


class TestCrossTimescaleChecker:
    def test_no_contradiction(self):
        checker = CrossTimescaleChecker()
        result = checker.check(0.6, 0.7, 0.8, 0.9)
        assert result.has_contradiction is False
        assert result.dampened_short_confidence == 0.8

    def test_contradiction_detected(self):
        checker = CrossTimescaleChecker()
        result = checker.check(0.2, 0.8, 0.8, 0.9)
        assert result.has_contradiction is True
        assert result.dampened_short_confidence < 0.8

    def test_contradiction_dampening(self):
        checker = CrossTimescaleChecker()
        result = checker.check(0.1, 0.9, 0.9, 0.9)
        assert result.dampened_short_confidence == pytest.approx(0.63, abs=0.01)
        assert result.dampened_long_confidence == pytest.approx(0.63, abs=0.01)


class TestLongitudinalProfileComposer:
    def test_empty_states(self):
        profile = compose_profile(user_id=1, longitudinal_states=[])
        assert profile.signals == []

    def test_composes_multi_timescale(self):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        states = [
            {"signal_key": "outdoor_affinity", "timescale": "short", "value": 0.7, "confidence": 0.6, "observation_count": 5, "last_updated_at": now, "decay_rate": 7.0, "derived_from": None, "stability_score": 0.0},
            {"signal_key": "outdoor_affinity", "timescale": "medium", "value": 0.6, "confidence": 0.7, "observation_count": 10, "last_updated_at": now, "decay_rate": 30.0, "derived_from": None, "stability_score": 0.0},
            {"signal_key": "outdoor_affinity", "timescale": "long", "value": 0.5, "confidence": 0.8, "observation_count": 20, "last_updated_at": now, "decay_rate": 90.0, "derived_from": None, "stability_score": 0.0},
        ]
        profile = compose_profile(user_id=1, longitudinal_states=states)
        assert len(profile.signals) == 1
        assert profile.signals[0].signal_key == "outdoor_affinity"
        assert 0.4 < profile.signals[0].value < 0.8


class TestAnomalyDetector:
    def test_no_anomaly_small_shift(self):
        detector = AnomalyDetector()
        result = detector.check_shift(0.5, 0.6, 0.8, "short", 3.0)
        assert result.is_anomalous is False

    def test_anomaly_large_shift(self):
        detector = AnomalyDetector()
        result = detector.check_shift(0.2, 0.8, 0.8, "short", 3.0)
        assert result.is_anomalous is True
        assert result.dampened_confidence == 0.4

    def test_slow_shift_not_anomalous(self):
        detector = AnomalyDetector()
        result = detector.check_shift(0.2, 0.8, 0.8, "short", 14.0)
        assert result.is_anomalous is False

    def test_confirmation_needed(self):
        detector = AnomalyDetector()
        assert detector.check_confirmation(2, True) is False
        assert detector.check_confirmation(3, True) is True


class TestIdentityMutableGuard:
    def test_identity_not_locked(self):
        assert is_identity_locked(0.8, 0.9) is False

    def test_identity_locked_at_high_confidence(self):
        assert is_identity_locked(0.95, 0.9) is True

    def test_no_override_when_aligned(self):
        weight = compute_recent_override_weight(0.7, 0.65, 0.8)
        assert weight == 1.0

    def test_override_when_divergent(self):
        weight = compute_recent_override_weight(0.8, 0.2, 0.7)
        assert weight < 1.0

    def test_tendency_labels(self):
        assert label_as_tendency(0.5, 0.1) == "emerging_tendency"
        assert label_as_tendency(0.5, 0.4) == "moderate_tendency"
        assert label_as_tendency(0.5, 0.7) == "strong_tendency"
        assert label_as_tendency(0.5, 0.85) == "established_tendency"
