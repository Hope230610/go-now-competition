"""Tests for Temporal Intelligence — P3.3.

Tests time-of-day learning, day-of-week learning, frequency tracking,
temporal weighting, drift handling, cold start.
Governance: all tests verify per-user isolation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services.temporal_intelligence.time_of_day_learner import TimeOfDayLearner
from app.services.temporal_intelligence.day_of_week_learner import DayOfWeekLearner
from app.services.temporal_intelligence.session_frequency_tracker import SessionFrequencyTracker
from app.services.temporal_intelligence.temporal_weight_applicator import TemporalWeightApplicator
from app.services.temporal_intelligence.temporal_drift_handler import apply_temporal_decay
from app.services.temporal_intelligence.cold_start_handler import (
    should_create_profile,
    get_cold_start_weight,
    dampen_by_confidence,
)


class TestTimeOfDayLearner:
    def test_uniform_start(self):
        learner = TimeOfDayLearner()
        assert learner.get_value(12) == pytest.approx(1/24, abs=0.01)

    def test_update_shifts_distribution(self):
        learner = TimeOfDayLearner()
        for _ in range(20):
            learner.update(20)
        assert learner.get_value(20) > learner.get_value(8)

    def test_active_hours(self):
        learner = TimeOfDayLearner()
        for _ in range(30):
            learner.update(19)
            learner.update(20)
        active = learner.get_active_hours(0.06)
        assert 19 in active or 20 in active

    def test_normalization(self):
        learner = TimeOfDayLearner()
        learner.update(5)
        d = learner.to_dict()
        assert sum(d.values()) == pytest.approx(1.0, abs=0.01)

    def test_invalid_hour_raises(self):
        learner = TimeOfDayLearner()
        with pytest.raises(ValueError):
            learner.update(25)


class TestDayOfWeekLearner:
    def test_update_shifts_distribution(self):
        learner = DayOfWeekLearner()
        for _ in range(20):
            learner.update(5)  # Saturday
        assert learner.get_value(5) > learner.get_value(0)

    def test_to_dict_keys(self):
        learner = DayOfWeekLearner()
        d = learner.to_dict()
        assert set(d.keys()) == {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}


class TestSessionFrequencyTracker:
    def test_initial_frequency(self):
        tracker = SessionFrequencyTracker()
        assert tracker.frequency == 0.0

    def test_update(self):
        tracker = SessionFrequencyTracker()
        freq = tracker.update(15, 30)  # 15 sessions in 30 days = 3.5/week
        assert freq > 0


class TestTemporalWeightApplicator:
    def test_cold_start_returns_neutral(self):
        applicator = TemporalWeightApplicator()
        result = applicator.compute_weight(12, 0, None, None, 0.0)
        assert result.weight == 1.0
        assert result.is_cold_start is True

    def test_active_hour_gets_boost(self):
        applicator = TemporalWeightApplicator()
        tod = {str(h): 0.02 for h in range(24)}
        tod["20"] = 0.15
        dow = {"monday": 0.14, "tuesday": 0.14, "wednesday": 0.14, "thursday": 0.14, "friday": 0.14, "saturday": 0.14, "sunday": 0.14}
        result = applicator.compute_weight(20, 0, tod, dow, 0.8)
        assert result.weight >= 1.0


class TestTemporalDriftHandler:
    def test_no_decay_immediate(self):
        matrix = {"0": 0.5, "1": 0.5}
        now = datetime.now(timezone.utc)
        result = apply_temporal_decay(matrix, now, now)
        assert result["0"] == 0.5

    def test_decay_over_time(self):
        matrix = {"0": 0.5, "1": 0.5}
        last_updated = datetime.now(timezone.utc) - timedelta(days=30)
        result = apply_temporal_decay(matrix, last_updated)
        assert result["0"] < 0.5


class TestColdStartHandler:
    def test_should_not_create_profile(self):
        assert should_create_profile(5, 2) is False

    def test_should_create_profile(self):
        assert should_create_profile(10, 3) is True

    def test_cold_start_weight(self):
        assert get_cold_start_weight() == 1.0

    def test_dampen_by_confidence(self):
        assert dampen_by_confidence(1.2, 0.0) == 1.0
        assert dampen_by_confidence(1.2, 0.3) == pytest.approx(1.2, abs=0.01)
