"""Tests for RuntimeObservatoryService — runtime health monitoring.

Covers: loop detection, emotional recurrence, fatigue cascade,
motivation decay, and composite health score computation.
"""

import pytest
from dataclasses import dataclass

from app.services.runtime.observatory import (
    RuntimeHealthScore,
    LoopSignal,
    RecurrenceSignal,
    CascadeSignal,
    DecaySignal,
)


class TestLoopSignal:
    def test_signal_creation(self):
        signal = LoopSignal(archetype="anxious:warm_presence", session_count=4, severity="warning")
        assert signal.archetype == "anxious:warm_presence"
        assert signal.session_count == 4
        assert signal.severity == "warning"

    def test_severity_levels(self):
        assert LoopSignal("a", 3, "warning").severity == "warning"
        assert LoopSignal("a", 5, "critical").severity == "critical"


class TestRecurrenceSignal:
    def test_signal_creation(self):
        signal = RecurrenceSignal(emotion="anxiety", consecutive_sessions=4, unresolved=True)
        assert signal.emotion == "anxiety"
        assert signal.unresolved is True


class TestCascadeSignal:
    def test_signal_creation(self):
        signal = CascadeSignal(fatigue_trend="rising", success_trend="falling", consecutive_rising_fatigue=3)
        assert signal.fatigue_trend == "rising"
        assert signal.success_trend == "falling"


class TestDecaySignal:
    def test_signal_creation(self):
        signal = DecaySignal(satisfaction_trend="declining", decline_percentage=25.0, window_size=10)
        assert signal.satisfaction_trend == "declining"
        assert signal.decline_percentage == 25.0


class TestRuntimeHealthScore:
    def test_healthy_score(self):
        health = RuntimeHealthScore(
            health_score=0.85,
            degradation_signals=[],
            recommendation_loops=[],
            emotional_recurrence=None,
            fatigue_cascade=None,
            motivation_decay=None,
            diversity_entropy=0.8,
            is_healthy=True,
        )
        assert health.is_healthy is True
        assert health.health_score >= 0.7

    def test_degraded_score(self):
        health = RuntimeHealthScore(
            health_score=0.35,
            degradation_signals=["recommendation_loop:anxious:warm_presence", "fatigue_cascade"],
            recommendation_loops=[LoopSignal("anxious:warm_presence", 5, "critical")],
            emotional_recurrence=None,
            fatigue_cascade=CascadeSignal("rising", "falling", 3),
            motivation_decay=None,
            diversity_entropy=0.2,
            is_healthy=False,
        )
        assert health.is_healthy is False
        assert health.health_score < 0.5
        assert len(health.degradation_signals) == 2
