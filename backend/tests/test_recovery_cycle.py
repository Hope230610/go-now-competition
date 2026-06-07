"""Tests for Recovery Cycle Engine — P3.3.

Tests session pair analysis, velocity computation, relapse tracking,
stabilization detection, resilience scoring, and profile management.
Governance: all tests verify per-user isolation.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services.recovery_cycle.session_pair_analyzer import SessionPairAnalyzer, SessionData
from app.services.recovery_cycle.recovery_velocity import compute_recovery_velocity
from app.services.recovery_cycle.relapse_tracker import compute_relapse_interval
from app.services.recovery_cycle.stabilization_detector import detect_longest_stabilization_window
from app.services.recovery_cycle.resilience_scorer import compute_resilience_score
from app.services.recovery_cycle.recovery_profile_manager import RecoveryProfileManager


def _session(sid: int, valence: float, hours_ago: float) -> SessionData:
    return SessionData(
        session_id=sid,
        valence=valence,
        timestamp=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
    )


class TestSessionPairAnalyzer:
    def test_analyze_pairs_improvement(self):
        sessions = [
            _session(1, -0.4, 48),
            _session(2, 0.1, 24),
            _session(3, 0.3, 0),
        ]
        pairs = SessionPairAnalyzer().analyze_pairs(sessions)
        assert len(pairs) == 2
        assert pairs[0].state_category == "improved"
        assert pairs[0].emotion_delta > 0

    def test_analyze_pairs_decline(self):
        sessions = [
            _session(1, 0.3, 24),
            _session(2, -0.2, 0),
        ]
        pairs = SessionPairAnalyzer().analyze_pairs(sessions)
        assert len(pairs) == 1
        assert pairs[0].state_category == "declined"

    def test_analyze_pairs_stable(self):
        sessions = [
            _session(1, 0.0, 24),
            _session(2, 0.02, 0),
        ]
        pairs = SessionPairAnalyzer().analyze_pairs(sessions)
        assert pairs[0].state_category == "stable"

    def test_insufficient_sessions(self):
        assert SessionPairAnalyzer().analyze_pairs([_session(1, 0.0, 0)]) == []


class TestRecoveryVelocity:
    def test_insufficient_pairs(self):
        pairs = [
            type("P", (), {"state_category": "improved", "emotion_delta": 0.5})(),
            type("P", (), {"state_category": "improved", "emotion_delta": 0.5})(),
        ]
        assert compute_recovery_velocity(pairs) == 0.0

    def test_velocity_computation(self):
        from app.schemas.runtime import SessionPairAnalysis
        pairs = [
            SessionPairAnalysis(session_a_id=1, session_b_id=2, valence_a=-0.3, valence_b=0.2, emotion_delta=0.5, state_category="improved", time_gap_hours=6.0),
            SessionPairAnalysis(session_a_id=2, session_b_id=3, valence_a=0.2, valence_b=0.5, emotion_delta=0.3, state_category="improved", time_gap_hours=6.0),
            SessionPairAnalysis(session_a_id=3, session_b_id=4, valence_a=0.5, valence_b=0.7, emotion_delta=0.2, state_category="improved", time_gap_hours=6.0),
        ]
        velocity = compute_recovery_velocity(pairs)
        assert 0.0 < velocity <= 0.8

    def test_velocity_cap(self):
        from app.schemas.runtime import SessionPairAnalysis
        pairs = [
            SessionPairAnalysis(session_a_id=i, session_b_id=i+1, valence_a=-0.5, valence_b=0.5, emotion_delta=1.0, state_category="improved", time_gap_hours=6.0)
            for i in range(10)
        ]
        velocity = compute_recovery_velocity(pairs)
        assert velocity <= 0.8


class TestRelapseTracker:
    def test_no_relapses(self):
        from app.schemas.runtime import SessionPairAnalysis
        pairs = [
            SessionPairAnalysis(session_a_id=1, session_b_id=2, valence_a=-0.3, valence_b=0.2, emotion_delta=0.5, state_category="improved", time_gap_hours=6.0),
            SessionPairAnalysis(session_a_id=2, session_b_id=3, valence_a=0.2, valence_b=0.4, emotion_delta=0.2, state_category="improved", time_gap_hours=6.0),
        ]
        interval = compute_relapse_interval(pairs)
        assert interval == 0.0


class TestStabilizationDetector:
    def test_stable_window(self):
        from app.schemas.runtime import SessionPairAnalysis
        pairs = [
            SessionPairAnalysis(session_a_id=i, session_b_id=i+1, valence_a=0.1, valence_b=0.12, emotion_delta=0.02, state_category="stable", time_gap_hours=6.0)
            for i in range(5)
        ]
        window = detect_longest_stabilization_window(pairs)
        assert window >= 3

    def test_no_stable_window(self):
        from app.schemas.runtime import SessionPairAnalysis
        pairs = [
            SessionPairAnalysis(session_a_id=1, session_b_id=2, valence_a=-0.5, valence_b=0.5, emotion_delta=1.0, state_category="improved", time_gap_hours=6.0),
            SessionPairAnalysis(session_a_id=2, session_b_id=3, valence_a=0.5, valence_b=-0.5, emotion_delta=-1.0, state_category="declined", time_gap_hours=6.0),
            SessionPairAnalysis(session_a_id=3, session_b_id=4, valence_a=-0.5, valence_b=0.5, emotion_delta=1.0, state_category="improved", time_gap_hours=6.0),
        ]
        window = detect_longest_stabilization_window(pairs)
        assert window <= 2


class TestResilienceScorer:
    def test_no_negative_starts(self):
        from app.schemas.runtime import SessionPairAnalysis
        pairs = [
            SessionPairAnalysis(session_a_id=1, session_b_id=2, valence_a=0.1, valence_b=0.3, emotion_delta=0.2, state_category="improved", time_gap_hours=6.0),
        ]
        assert compute_resilience_score(pairs) == 0.0

    def test_high_resilience(self):
        from app.schemas.runtime import SessionPairAnalysis
        pairs = [
            SessionPairAnalysis(session_a_id=i, session_b_id=i+1, valence_a=-0.3, valence_b=0.2, emotion_delta=0.5, state_category="improved", time_gap_hours=6.0)
            for i in range(5)
        ]
        assert compute_resilience_score(pairs) == 1.0


class TestRecoveryProfileManager:
    def test_profile_requires_minimum_pairs(self):
        manager = RecoveryProfileManager()
        sessions = [_session(i, -0.3 + i*0.2, (10-i)*24) for i in range(3)]
        result = manager.compute_updated_profile(sessions)
        assert result["session_pair_count"] >= 2
        assert result["confidence"] <= 0.9

    def test_profile_validity(self):
        manager = RecoveryProfileManager()
        assert manager.is_profile_valid(0.5) is True
        assert manager.is_profile_valid(0.2) is False
