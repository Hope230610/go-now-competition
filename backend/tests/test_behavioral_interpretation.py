"""Tests for Behavioral Interpretation — hesitation, recovery, anchoring, resistance.

Phase 3.2: Adaptive Behavioral Runtime

Tests the rule-based interpretation engine for behavioral patterns.
All tests verify deterministic output from event patterns.
"""

import pytest
from datetime import datetime, timezone, timedelta

from app.services.behavioral_interpretation.interpreter import (
    BehavioralInterpreter,
    INTERPRETATION_SIGNAL_MAP,
)


class TestBehavioralInterpreter:
    """Test behavioral interpretation from event patterns."""

    def setup_method(self):
        self.interpreter = BehavioralInterpreter()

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
        result = self.interpreter.interpret([])
        assert len(result) == 0

    def test_hesitation_detection(self):
        """High dwell without follow-through → hesitation_state."""
        events = []
        for i in range(4):
            events.append(self._make_event(
                "dwell", "cafe", place_id=i,
                event_data={"dwell_seconds": 30},
                event_id=i + 1,
            ))
        result = self.interpreter.interpret(events)
        keys = [r.interpretation_key for r in result]
        assert "hesitation_state" in keys

    def test_no_hesitation_when_action_follows(self):
        """Dwell followed by save → no hesitation."""
        events = []
        for i in range(4):
            events.append(self._make_event(
                "dwell", "cafe", place_id=i,
                event_data={"dwell_seconds": 30},
                event_id=i + 1,
            ))
            events.append(self._make_event(
                "save", "cafe", place_id=i,
                event_id=i + 10,
                hours_ago=0,
            ))
        result = self.interpreter.interpret(events)
        keys = [r.interpretation_key for r in result]
        assert "hesitation_state" not in keys

    def test_recovery_seeking_detection(self):
        """3+ saves of cafe/quiet places within 7 days → low_pressure_recovery_seeking."""
        events = [
            self._make_event("save", "cafe", event_id=i, hours_ago=i * 24)
            for i in range(4)
        ]
        result = self.interpreter.interpret(events, emotion_valence=-0.5)
        keys = [r.interpretation_key for r in result]
        assert "low_pressure_recovery_seeking" in keys

    def test_recovery_seeking_lower_confidence_during_positive_valence(self):
        """Same pattern during positive valence → lower confidence."""
        events = [
            self._make_event("save", "cafe", event_id=i, hours_ago=i * 24)
            for i in range(4)
        ]
        neg_result = self.interpreter.interpret(events, emotion_valence=-0.5)
        pos_result = self.interpreter.interpret(events, emotion_valence=0.5)

        neg_interp = next(r for r in neg_result if r.interpretation_key == "low_pressure_recovery_seeking")
        pos_interp = next(r for r in pos_result if r.interpretation_key == "low_pressure_recovery_seeking")

        assert neg_interp.confidence >= pos_interp.confidence

    def test_emotional_anchoring_detection(self):
        """3+ visits to same place_id → emotional_anchor."""
        events = [
            self._make_event("visit", "cafe", place_id=42, event_id=i, hours_ago=i * 48)
            for i in range(4)
        ]
        result = self.interpreter.interpret(events)
        keys = [r.interpretation_key for r in result]
        assert "emotional_anchor" in keys

    def test_category_anchoring_detection(self):
        """5+ visits to same activity_type → category_anchor."""
        events = [
            self._make_event("visit", "cafe", place_id=i, event_id=i, hours_ago=i * 24)
            for i in range(6)
        ]
        result = self.interpreter.interpret(events)
        keys = [r.interpretation_key for r in result]
        assert "category_anchor" in keys

    def test_stimulation_resistance_detection(self):
        """3+ dismissals of high-stimulation places → stimulation_resistance."""
        events = [
            self._make_event("dismiss", "bar", event_id=i, hours_ago=i * 24)
            for i in range(4)
        ]
        result = self.interpreter.interpret(events)
        keys = [r.interpretation_key for r in result]
        assert "stimulation_resistance" in keys

    def test_interpretations_are_deterministic(self):
        """Same input → same output."""
        events = [
            self._make_event("dwell", "cafe", event_data={"dwell_seconds": 30}, event_id=i)
            for i in range(4)
        ]
        result1 = self.interpreter.interpret(events)
        result2 = self.interpreter.interpret(events)
        assert len(result1) == len(result2)
        for r1, r2 in zip(result1, result2):
            assert r1.interpretation_key == r2.interpretation_key
            assert r1.confidence == r2.confidence

    def test_all_interpretations_have_evidence_events(self):
        """Every interpretation must be traceable to source events."""
        events = [
            self._make_event("save", "cafe", event_id=i, hours_ago=i * 24)
            for i in range(5)
        ] + [
            self._make_event("dwell", "cafe", event_data={"dwell_seconds": 30}, event_id=i + 10)
            for i in range(4)
        ]
        result = self.interpreter.interpret(events, emotion_valence=-0.5)
        for interp in result:
            assert len(interp.evidence_events) > 0
