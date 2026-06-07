"""Tests for Governance Boundaries — what the system may and may not learn.

Phase 3.2: Adaptive Behavioral Runtime

Validates that the preference signal system respects governance boundaries:
- Only signals from the closed taxonomy are produced
- No personality inference or clinical labels
- No cross-user inference
- Signal auditability (traceable to source events)
"""

import pytest

from app.services.preferences.signal_registry import SIGNAL_KEYS, is_valid_signal_key
from app.services.preferences.signal_extractor import SignalExtractor
from app.services.behavioral_interpretation.interpreter import (
    BehavioralInterpreter,
    INTERPRETATION_SIGNAL_MAP,
)


class TestGovernanceBoundaries:
    """Verify the system cannot produce signals outside the taxonomy."""

    def _make_event(self, event_type, place_type=None, event_id=1):
        from datetime import datetime, timezone
        return {
            "id": event_id,
            "event_type": event_type,
            "place_type": place_type,
            "place_id": 1,
            "event_data": None,
            "created_at": datetime.now(timezone.utc),
        }

    def test_extractor_only_produces_taxonomy_keys(self):
        """All extracted signals must be in the closed taxonomy."""
        extractor = SignalExtractor()
        events = [
            self._make_event("visit", "cafe", i) for i in range(10)
        ]
        events += [
            self._make_event("save", "cafe", i + 10) for i in range(5)
        ]
        result = extractor.extract_all(events)
        for key in result:
            assert is_valid_signal_key(key), f"Signal key {key!r} not in taxonomy"

    def test_interpreter_only_maps_to_taxonomy_keys(self):
        """All interpretation signal contributions must target taxonomy keys."""
        for interp_key, contributions in INTERPRETATION_SIGNAL_MAP.items():
            for signal_key, weight in contributions:
                assert is_valid_signal_key(signal_key), (
                    f"Interpretation {interp_key!r} maps to unknown signal {signal_key!r}"
                )

    def test_no_personality_labels_in_taxonomy(self):
        """Taxonomy must not contain personality-typing labels."""
        prohibited_patterns = [
            "introvert", "extrovert", "anxious", "depress",
            "personality", "diagnosis", "clinical", "mental",
            "neurotic", "agreeable", "conscientious",
        ]
        for key in SIGNAL_KEYS:
            for pattern in prohibited_patterns:
                assert pattern not in key.lower(), (
                    f"Signal key {key!r} contains prohibited pattern {pattern!r}"
                )

    def test_no_clinical_labels_in_interpretations(self):
        """Interpretation keys must not contain clinical/medical terms."""
        prohibited = [
            "anxiety", "depression", "burnout", "loneliness",
            "diagnosis", "disorder", "syndrome", "crisis",
            "mental_health", "psychiatric",
        ]
        for key in INTERPRETATION_SIGNAL_MAP:
            for pattern in prohibited:
                assert pattern not in key.lower(), (
                    f"Interpretation key {key!r} contains prohibited pattern {pattern!r}"
                )


class TestAuditability:
    """Verify signals are traceable to source events."""

    def _make_event(self, event_type, place_type=None, event_id=1):
        from datetime import datetime, timezone
        return {
            "id": event_id,
            "event_type": event_type,
            "place_type": place_type,
            "place_id": 1,
            "event_data": None,
            "created_at": datetime.now(timezone.utc),
        }

    def test_extracted_signals_contain_event_ids(self):
        """All extracted signals must include the event IDs they were derived from."""
        extractor = SignalExtractor()
        events = [
            self._make_event("visit", "cafe", i) for i in range(5)
        ]
        result = extractor.extract_all(events)
        for key, signal in result.items():
            assert isinstance(signal.event_ids, list)
            # Each event_id should be one of the source event IDs
            for eid in signal.event_ids:
                assert eid in [e["id"] for e in events]


class TestCrossUserIsolation:
    """Verify no cross-user signal inference occurs."""

    def test_profile_builder_is_user_scoped(self):
        """PreferenceProfileBuilder builds profiles per user, not across users."""
        from app.services.preferences.preference_profile import PreferenceProfileBuilder
        from app.schemas.preferences import PreferenceSignalRead
        from datetime import datetime, timezone

        builder = PreferenceProfileBuilder()
        signal = PreferenceSignalRead(
            signal_key="indoor_affinity",
            value=0.8, confidence=0.5, observation_count=5,
            last_updated_at=datetime.now(timezone.utc),
            decay_rate=14.0, stability_score=0.5,
        )

        profile_a = builder.build(user_id=1, signals=[signal])
        profile_b = builder.build(user_id=2, signals=[])

        assert profile_a.user_id == 1
        assert len(profile_a.signals) == 1
        assert profile_b.user_id == 2
        assert len(profile_b.signals) == 0
