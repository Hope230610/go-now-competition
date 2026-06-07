"""Unit tests for BehavioralLevelClassifier — level detection pure functions."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import pytest

from app.models.behavior.action_session import ActionState
from app.services.behavior.behavioral_level_classifier import (
    LEVEL_ACTION_TRIGGERED,
    LEVEL_COGNITIVE_RELEASE,
    LEVEL_FROZEN,
    LEVEL_REALITY_EXPOSURE,
    LEVEL_RECOVERED,
    LEVEL_STABLE_CONTACT,
    _detect_level_five,
    _detect_level_four,
    _detect_level_one,
    _detect_level_three,
    _detect_level_two,
    _detect_level_zero,
)


# ---------------------------------------------------------------------------
# Mock objects (lightweight dataclasses matching attribute shapes)
# ---------------------------------------------------------------------------

@dataclass
class MockActionSession:
    action_state: str = ActionState.NAVIGATING
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    place_id: int | None = None
    navigation_opened_at: datetime | None = None
    departure_confirmed_at: datetime | None = None


@dataclass
class MockEvent:
    event_type: str = "visit"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# ---------------------------------------------------------------------------
# Level 0 — FROZEN
# ---------------------------------------------------------------------------

class TestLevelZero:
    def test_level_zero_no_sessions(self):
        """No recent sessions → frozen."""
        assert _detect_level_zero(MockActionSession(), []) is True

    def test_level_zero_all_abandoned(self):
        """All sessions ABANDONED without progress → frozen."""
        sessions = [
            MockActionSession(action_state=ActionState.ABANDONED),
            MockActionSession(action_state=ActionState.ABANDONED),
        ]
        assert _detect_level_zero(MockActionSession(), sessions) is True

    def test_level_zero_has_active(self):
        """Session with DEPARTED state → not frozen."""
        sessions = [
            MockActionSession(action_state=ActionState.DEPARTED),
        ]
        assert _detect_level_zero(MockActionSession(), sessions) is False


# ---------------------------------------------------------------------------
# Level 1 — COGNITIVE_RELEASE
# ---------------------------------------------------------------------------

class TestLevelOne:
    def test_level_one_has_interaction(self):
        """Events include a visit → cognitive release detected."""
        events = [MockEvent(event_type="visit")]
        assert _detect_level_one(user_id=1, recent_events=events) is True

    def test_level_one_no_interaction(self):
        """Empty events → no cognitive release."""
        assert _detect_level_one(user_id=1, recent_events=[]) is False


# ---------------------------------------------------------------------------
# Level 2 — ACTION_TRIGGERED
# ---------------------------------------------------------------------------

class TestLevelTwo:
    def test_level_two_stalled_navigating(self):
        """Session NAVIGATING for 45 min → stalled, level 2."""
        session = MockActionSession(
            action_state=ActionState.NAVIGATING,
            created_at=datetime.now(timezone.utc) - timedelta(minutes=45),
        )
        assert _detect_level_two(session) is True

    def test_level_two_fresh_navigating(self):
        """Session NAVIGATING for 5 min → not stalled."""
        session = MockActionSession(
            action_state=ActionState.NAVIGATING,
            created_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        assert _detect_level_two(session) is False

    def test_level_two_abandoned_no_progress(self):
        """Session ABANDONED (not in advanced states) → level 2."""
        session = MockActionSession(action_state=ActionState.ABANDONED)
        assert _detect_level_two(session) is True


# ---------------------------------------------------------------------------
# Level 3 — REALITY_EXPOSURE
# ---------------------------------------------------------------------------

class TestLevelThree:
    def test_level_three_advanced_state(self):
        """Session in DEPARTED state → level 3."""
        session = MockActionSession(action_state=ActionState.DEPARTED)
        assert _detect_level_three(session, rrs=None, reality_contact=None) is True

    def test_level_three_rrs_signal(self):
        """RRS >= 0.4 with positive reality_contact → level 3."""
        session = MockActionSession(action_state=ActionState.NAVIGATING)
        assert _detect_level_three(session, rrs=0.5, reality_contact=0.3) is True


# ---------------------------------------------------------------------------
# Level 4 — STABLE_CONTACT
# ---------------------------------------------------------------------------

class TestLevelFour:
    def test_level_four_insufficient_sessions(self):
        """Only 1 session at level 3 → not enough for level 4."""
        assert _detect_level_four(
            recent_levels=[3],
            recent_rrs_values=[0.6],
            dwell_stability=0.6,
        ) is False

    def test_level_four_consecutive(self):
        """Last 2 levels are [3, 3] with sufficient RRS and dwell stability."""
        assert _detect_level_four(
            recent_levels=[3, 3],
            recent_rrs_values=[0.5, 0.6],
            dwell_stability=0.6,
        ) is True

    def test_level_four_low_rrs(self):
        """Last 2 levels [3, 3] but most recent RRS below 0.5 → not level 4."""
        assert _detect_level_four(
            recent_levels=[3, 3],
            recent_rrs_values=[0.5, 0.3],
            dwell_stability=0.6,
        ) is False


# ---------------------------------------------------------------------------
# Level 5 — RECOVERED
# ---------------------------------------------------------------------------

class TestLevelFive:
    def test_level_five_insufficient_sessions(self):
        """Only 2 sessions at level 4 → not enough for level 5."""
        assert _detect_level_five(
            recent_levels=[4, 4],
            recent_rrs_values=[0.6, 0.7],
            recent_emotion_deltas=[0.1, 0.2],
            recent_timestamps=[
                datetime.now(timezone.utc) - timedelta(days=10),
                datetime.now(timezone.utc),
            ],
        ) is False

    def test_level_five_short_span(self):
        """3 sessions at level 4 but spanning only 3 days → not level 5."""
        assert _detect_level_five(
            recent_levels=[4, 4, 4],
            recent_rrs_values=[0.6, 0.6, 0.7],
            recent_emotion_deltas=[0.1, 0.2, 0.3],
            recent_timestamps=[
                datetime.now(timezone.utc) - timedelta(days=3),
                datetime.now(timezone.utc) - timedelta(days=1),
                datetime.now(timezone.utc),
            ],
        ) is False

    def test_level_five_complete(self):
        """3 sessions at level 4 spanning 10 days with positive emotion delta trend."""
        assert _detect_level_five(
            recent_levels=[4, 4, 4],
            recent_rrs_values=[0.6, 0.65, 0.7],
            recent_emotion_deltas=[0.1, 0.2, 0.4],
            recent_timestamps=[
                datetime.now(timezone.utc) - timedelta(days=10),
                datetime.now(timezone.utc) - timedelta(days=5),
                datetime.now(timezone.utc),
            ],
        ) is True
