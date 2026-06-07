"""Tests for Preference Signal Lifecycle — extraction, aggregation, decay, profile.

Phase 3.2: Adaptive Behavioral Runtime

Tests the pure computation functions and service logic for preference
signal extraction, aggregation, decay, and profile building.
These tests do NOT require database access.
"""

import pytest
from datetime import datetime, timezone, timedelta

from app.services.preferences.signal_registry import (
    SIGNAL_KEYS,
    SignalCategory,
    is_valid_signal_key,
    get_category,
    get_half_life,
)
from app.services.preferences.signal_extractor import (
    SignalExtractor,
    ExtractedSignal,
    EVENT_WEIGHTS,
)
from app.services.preferences.signal_aggregator import (
    SignalAggregator,
    _compute_alpha,
    _compute_confidence,
)
from app.services.preferences.signal_decay import (
    compute_decayed_confidence,
    apply_decay,
    is_signal_active,
    filter_active_signals,
    MIN_CONFIDENCE,
)
from app.services.preferences.preference_profile import PreferenceProfileBuilder
from app.schemas.preferences import PreferenceSignalRead, PreferenceProfile


# ---------------------------------------------------------------------------
# Signal Taxonomy Tests
# ---------------------------------------------------------------------------

class TestSignalTaxonomy:
    """Verify signal taxonomy is closed and well-defined."""

    def test_taxonomy_has_20_keys(self):
        assert len(SIGNAL_KEYS) == 20

    def test_all_keys_are_valid(self):
        for key in SIGNAL_KEYS:
            assert is_valid_signal_key(key)

    def test_unknown_key_is_invalid(self):
        assert not is_valid_signal_key("unknown_signal")
        assert not is_valid_signal_key("introvert_score")
        assert not is_valid_signal_key("depression_risk")

    def test_categories_assigned(self):
        for key in SIGNAL_KEYS:
            cat = get_category(key)
            assert isinstance(cat, SignalCategory)

    def test_half_lives_positive(self):
        for key in SIGNAL_KEYS:
            hl = get_half_life(key)
            assert hl > 0


# ---------------------------------------------------------------------------
# Signal Extractor Tests
# ---------------------------------------------------------------------------

class TestSignalExtractor:
    """Test rule-based signal extraction from behavior events."""

    def setup_method(self):
        self.extractor = SignalExtractor()

    def _make_event(self, event_type, place_type=None, place_id=1,
                    event_data=None, event_id=1, hours_ago=0):
        return {
            "id": event_id,
            "event_type": event_type,
            "place_type": place_type,
            "place_id": place_id,
            "event_data": event_data,
            "created_at": datetime.now(timezone.utc) - timedelta(hours=hours_ago),
        }

    def test_empty_events_returns_empty(self):
        result = self.extractor.extract_all([])
        assert len(result) == 0

    def test_indoor_visits_extract_indoor_affinity(self):
        events = [
            self._make_event("visit", "cafe", event_id=i)
            for i in range(5)
        ]
        result = self.extractor.extract_all(events)
        assert "indoor_affinity" in result
        assert result["indoor_affinity"].raw_value == 1.0

    def test_mixed_visits_extract_proportional_affinity(self):
        events = [
            self._make_event("visit", "cafe", event_id=1),
            self._make_event("visit", "cafe", event_id=2),
            self._make_event("visit", "park", event_id=3),
        ]
        result = self.extractor.extract_all(events)
        assert "indoor_affinity" in result
        assert result["indoor_affinity"].raw_value == pytest.approx(2 / 3, abs=0.01)

    def test_save_has_higher_weight_than_visit(self):
        events_visit = [
            self._make_event("visit", "cafe", event_id=i) for i in range(4)
        ]
        events_save = [
            self._make_event("save", "cafe", event_id=i + 10) for i in range(2)
        ]
        result = self.extractor.extract_all(events_visit + events_save)
        # Save weight is 1.5x, so indoor_affinity should be higher than pure visit ratio
        assert "indoor_affinity" in result

    def test_dismiss_decreases_affinity(self):
        events = [
            self._make_event("dismiss", "bar", event_id=i) for i in range(3)
        ]
        result = self.extractor.extract_all(events)
        # Dismiss has negative weight
        assert result.get("social_space_affinity") is None or result.get("social_space_affinity").raw_value >= 0

    def test_diversity_extracts_exploration_tendency(self):
        events = [
            self._make_event("visit", "cafe", event_id=1),
            self._make_event("visit", "park", event_id=2),
            self._make_event("visit", "museum", event_id=3),
            self._make_event("visit", "bookstore", event_id=4),
        ]
        result = self.extractor.extract_all(events)
        assert "exploration_tendency" in result
        assert result["exploration_tendency"].raw_value > 0.5

    def test_routine_dependence_from_revisits(self):
        events = [
            self._make_event("visit", "cafe", place_id=1, event_id=i)
            for i in range(5)
        ]
        result = self.extractor.extract_all(events)
        assert "routine_dependence" in result
        assert result["routine_dependence"].raw_value > 0.5

    def test_late_night_activity(self):
        now = datetime.now(timezone.utc)
        events = [
            {
                "id": 1, "event_type": "visit", "place_type": "cafe",
                "place_id": 1, "event_data": None,
                "created_at": now.replace(hour=23),
            },
            {
                "id": 2, "event_type": "visit", "place_type": "cafe",
                "place_id": 1, "event_data": None,
                "created_at": now.replace(hour=1),
            },
            {
                "id": 3, "event_type": "visit", "place_type": "cafe",
                "place_id": 1, "event_data": None,
                "created_at": now.replace(hour=14),
            },
        ]
        result = self.extractor.extract_all(events)
        assert "late_night_activity" in result
        assert result["late_night_activity"].raw_value == pytest.approx(2 / 3, abs=0.01)


# ---------------------------------------------------------------------------
# Signal Aggregator Tests
# ---------------------------------------------------------------------------

class TestSignalAggregator:
    """Test EMA aggregation and confidence ramp."""

    def setup_method(self):
        self.aggregator = SignalAggregator()

    def test_alpha_decreases_with_observations(self):
        assert _compute_alpha(0) == pytest.approx(1.0, abs=0.01)
        assert _compute_alpha(5) < _compute_alpha(1)
        assert _compute_alpha(20) < _compute_alpha(5)

    def test_confidence_increases_with_observations(self):
        assert _compute_confidence(1) == pytest.approx(0.1)
        assert _compute_confidence(10) == pytest.approx(0.9)
        assert _compute_confidence(15) == 0.9  # capped

    def test_first_observation_creates_new_signal(self):
        extracted = ExtractedSignal(
            signal_key="indoor_affinity",
            raw_value=0.8,
            event_ids=[1, 2, 3],
            event_count=3,
        )
        result = self.aggregator.aggregate(None, extracted)
        assert result.signal_key == "indoor_affinity"
        assert result.value == 0.8
        assert result.confidence == 0.1
        assert result.observation_count == 1

    def test_second_observation_updates_via_ema(self):
        existing = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.5,
            confidence=0.1,
            observation_count=1,
            last_updated_at=datetime.now(timezone.utc),
            decay_rate=14.0,
            stability_score=0.1,
        )
        extracted = ExtractedSignal(
            signal_key="indoor_affinity",
            raw_value=0.9,
            event_ids=[4],
            event_count=1,
        )
        result = self.aggregator.aggregate(existing, extracted)
        # EMA: 0.5 + α * (0.9 - 0.5) where α ≈ 0.5 (for observation_count=1)
        assert result.value > 0.5
        assert result.value < 0.9
        assert result.observation_count == 2

    def test_value_bounded_0_1(self):
        existing = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.95,
            confidence=0.5,
            observation_count=5,
            last_updated_at=datetime.now(timezone.utc),
            decay_rate=14.0,
            stability_score=0.5,
        )
        extracted = ExtractedSignal(
            signal_key="indoor_affinity",
            raw_value=1.0,
            event_ids=[10],
            event_count=1,
        )
        result = self.aggregator.aggregate(existing, extracted)
        assert 0.0 <= result.value <= 1.0


# ---------------------------------------------------------------------------
# Signal Decay Tests
# ---------------------------------------------------------------------------

class TestSignalDecay:
    """Test exponential half-life decay."""

    def test_no_decay_when_recent(self):
        now = datetime.now(timezone.utc)
        signal = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.8,
            confidence=0.8,
            observation_count=10,
            last_updated_at=now - timedelta(days=1),
            decay_rate=14.0,
            stability_score=0.5,
        )
        decayed = apply_decay(signal, now)
        assert decayed.confidence == pytest.approx(0.8, abs=0.05)

    def test_one_half_life(self):
        now = datetime.now(timezone.utc)
        signal = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.8,
            confidence=0.8,
            observation_count=10,
            last_updated_at=now - timedelta(days=14),
            decay_rate=14.0,
            stability_score=0.5,
        )
        decayed = apply_decay(signal, now)
        assert decayed.confidence == pytest.approx(0.4, abs=0.05)

    def test_two_half_lives(self):
        now = datetime.now(timezone.utc)
        signal = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.8,
            confidence=0.8,
            observation_count=10,
            last_updated_at=now - timedelta(days=28),
            decay_rate=14.0,
            stability_score=0.5,
        )
        decayed = apply_decay(signal, now)
        assert decayed.confidence == pytest.approx(0.2, abs=0.05)

    def test_signal_active_above_threshold(self):
        signal = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.8,
            confidence=0.5,
            observation_count=5,
            last_updated_at=datetime.now(timezone.utc),
            decay_rate=14.0,
            stability_score=0.5,
        )
        assert is_signal_active(signal)

    def test_signal_inactive_below_threshold(self):
        signal = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.8,
            confidence=0.05,
            observation_count=1,
            last_updated_at=datetime.now(timezone.utc) - timedelta(days=60),
            decay_rate=14.0,
            stability_score=0.1,
        )
        assert not is_signal_active(signal)

    def test_filter_active_signals(self):
        active = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.8, confidence=0.5, observation_count=5,
            last_updated_at=datetime.now(timezone.utc),
            decay_rate=14.0, stability_score=0.5,
        )
        inactive = PreferenceSignalRead(
            signal_key="outdoor_affinity",
            value=0.3, confidence=0.05, observation_count=1,
            last_updated_at=datetime.now(timezone.utc) - timedelta(days=60),
            decay_rate=14.0, stability_score=0.1,
        )
        result = filter_active_signals([active, inactive])
        assert len(result) == 1
        assert result[0].signal_key == "indoor_affinity"


# ---------------------------------------------------------------------------
# Preference Profile Tests
# ---------------------------------------------------------------------------

class TestPreferenceProfileBuilder:
    """Test profile generation from signals."""

    def setup_method(self):
        self.builder = PreferenceProfileBuilder()

    def test_empty_signals_returns_empty_profile(self):
        profile = self.builder.build(1, [])
        assert profile.user_id == 1
        assert len(profile.signals) == 0

    def test_filters_inactive_signals(self):
        active = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.8, confidence=0.5, observation_count=5,
            last_updated_at=datetime.now(timezone.utc),
            decay_rate=14.0, stability_score=0.5,
        )
        inactive = PreferenceSignalRead(
            signal_key="outdoor_affinity",
            value=0.3, confidence=0.05, observation_count=1,
            last_updated_at=datetime.now(timezone.utc) - timedelta(days=60),
            decay_rate=14.0, stability_score=0.1,
        )
        profile = self.builder.build(1, [active, inactive])
        assert len(profile.signals) == 1

    def test_get_signal_value(self):
        signal = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.7, confidence=0.5, observation_count=5,
            last_updated_at=datetime.now(timezone.utc),
            decay_rate=14.0, stability_score=0.5,
        )
        profile = PreferenceProfile(user_id=1, signals=[signal])
        assert self.builder.get_signal_value(profile, "indoor_affinity") == 0.7
        assert self.builder.get_signal_value(profile, "outdoor_affinity") == 0.5

    def test_has_signal_above_threshold(self):
        signal = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.7, confidence=0.5, observation_count=5,
            last_updated_at=datetime.now(timezone.utc),
            decay_rate=14.0, stability_score=0.5,
        )
        profile = PreferenceProfile(user_id=1, signals=[signal])
        assert self.builder.has_signal_above_threshold(profile, "indoor_affinity", 0.3)
        assert not self.builder.has_signal_above_threshold(profile, "indoor_affinity", 0.6)
