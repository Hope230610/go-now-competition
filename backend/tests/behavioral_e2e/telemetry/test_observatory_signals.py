"""Behavioral E2E: Observatory signal detection tests.

Validates that RuntimeObservatoryService correctly detects recommendation
loops, emotional recurrence, and avoids false positives on healthy state.
All tests seed DB directly via behavioral_db fixture.
"""

import pytest

from app.services.runtime.observatory import (
    detect_recommendation_loops,
    detect_emotional_recurrence,
    detect_fatigue_cascade,
    detect_motivation_decay,
    LoopSignal,
    RecurrenceSignal,
)
from app.models.behavior.behavior_policy_log import BehaviorPolicyLog


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _seed_policy_logs(
    db,
    user_id: int,
    entries: list[dict],
):
    """Insert BehaviorPolicyLog rows and flush.

    Each dict in *entries* maps column names to values.  Session IDs
    default to sequential 1000+ if not supplied.
    """
    base_session = 1000
    for idx, overrides in enumerate(entries):
        log = BehaviorPolicyLog(
            session_id=overrides.pop("session_id", base_session + idx),
            user_id=user_id,
            policy=overrides.pop("policy", "emotional_match"),
            policy_source=overrides.pop("policy_source", "rule"),
            strength=overrides.pop("strength", 0.5),
            emotion_primary=overrides.pop("emotion_primary", "neutral"),
            emotion_intensity=overrides.pop("emotion_intensity", 0.5),
            emotion_valence=overrides.pop("emotion_valence", 0.0),
            p_go_out=overrides.pop("p_go_out", 0.5),
            p_stay_home=overrides.pop("p_stay_home", 0.3),
            p_delay_action=overrides.pop("p_delay_action", 0.2),
            went_outcome=overrides.pop("went_outcome", None),
            satisfaction=overrides.pop("satisfaction", None),
            mood_after=overrides.pop("mood_after", None),
            **overrides,
        )
        db.add(log)
    await db.flush()


async def _seed_emotion_sessions_and_recommendations(
    db,
    user_id: int,
    session_data: list[dict],
):
    """Insert EmotionSession + EmotionAnalysis + Recommendation triples.

    Each dict: {session_id, primary_emotion, mood_after}
    """
    from app.models.emotion.emotion_session import EmotionSession
    from app.models.emotion.emotion_analysis import EmotionAnalysis
    from app.models.recommendation.recommendation import Recommendation
    from app.enums import FeedbackStatus

    for data in session_data:
        sid = data["session_id"]
        emotion = data.get("primary_emotion", "sadness")
        mood = data.get("mood_after", "same")

        session = EmotionSession(
            id=sid,
            user_id=user_id,
            status="completed",
        )
        db.add(session)
        await db.flush()

        analysis = EmotionAnalysis(
            session_id=sid,
            primary_emotion=emotion,
            primary_emotion_label=emotion,
            intensity=0.6,
            confidence=0.8,
            analysis_result={"primary_emotion": emotion},
        )
        db.add(analysis)

        rec = Recommendation(
            session_id=sid,
            user_id=user_id,
            status="generated",
            feedback_status=FeedbackStatus.COMPLETED,
            strategy_used="emotional_match",
            total_items=1,
            satisfaction=3,
            mood_after=mood,
        )
        db.add(rec)
    await db.flush()


# ---------------------------------------------------------------------------
# Loop detection tests
# ---------------------------------------------------------------------------

@pytest.mark.behavioral_e2e
@pytest.mark.asyncio
class TestLoopDetection:
    """Verify detect_recommendation_loops identifies repeated archetypes."""

    async def test_loop_detected_for_same_archetype(self, behavioral_db):
        """Repeated same emotion+policy should emit a LoopSignal."""
        user_id = 1
        # Insert 5 sessions with identical emotion + policy (threshold default=3)
        await _seed_policy_logs(behavioral_db, user_id, [
            {"emotion_primary": "anxiety", "policy": "warm_presence"},
            {"emotion_primary": "anxiety", "policy": "warm_presence"},
            {"emotion_primary": "anxiety", "policy": "warm_presence"},
            {"emotion_primary": "anxiety", "policy": "warm_presence"},
            {"emotion_primary": "anxiety", "policy": "warm_presence"},
        ])
        await behavioral_db.commit()

        loops = await detect_recommendation_loops(behavioral_db, user_id, threshold=3)

        assert len(loops) >= 1
        archetypes = [l.archetype for l in loops]
        assert "anxiety:warm_presence" in archetypes

        signal = next(l for l in loops if l.archetype == "anxiety:warm_presence")
        assert signal.session_count == 5
        # 5 >= threshold(3) + 2 → critical
        assert signal.severity == "critical"

    async def test_loop_warning_at_threshold(self, behavioral_db):
        """Exactly at threshold should produce 'warning' severity."""
        user_id = 1
        await _seed_policy_logs(behavioral_db, user_id, [
            {"emotion_primary": "boredom", "policy": "explore_nudge"},
            {"emotion_primary": "boredom", "policy": "explore_nudge"},
            {"emotion_primary": "boredom", "policy": "explore_nudge"},
        ])
        await behavioral_db.commit()

        loops = await detect_recommendation_loops(behavioral_db, user_id, threshold=3)

        assert len(loops) == 1
        assert loops[0].severity == "warning"

    async def test_loop_ignores_different_archetypes(self, behavioral_db):
        """Mixed archetypes should NOT trigger loop detection."""
        user_id = 1
        await _seed_policy_logs(behavioral_db, user_id, [
            {"emotion_primary": "anxiety", "policy": "warm_presence"},
            {"emotion_primary": "boredom", "policy": "explore_nudge"},
            {"emotion_primary": "sadness", "policy": "gentle_push"},
            {"emotion_primary": "fatigue", "policy": "rest_suggest"},
            {"emotion_primary": "excitement", "policy": "momentum_ride"},
        ])
        await behavioral_db.commit()

        loops = await detect_recommendation_loops(behavioral_db, user_id, threshold=3)
        assert loops == []


@pytest.mark.behavioral_e2e
@pytest.mark.asyncio
class TestNoFalsePositiveHealthy:
    """Verify no signals are emitted when user data looks healthy."""

    async def test_no_loop_signal_with_varied_archetypes(self, behavioral_db):
        """Varied policy/emotion combos should produce zero loop signals."""
        user_id = 1
        policies = [
            ("anxiety", "warm_presence"),
            ("boredom", "explore_nudge"),
            ("sadness", "gentle_push"),
            ("fatigue", "rest_suggest"),
            ("anxiety", "gentle_push"),
            ("boredom", "warm_presence"),
            ("excitement", "momentum_ride"),
        ]
        entries = [
            {"emotion_primary": e, "policy": p}
            for e, p in policies
        ]
        await _seed_policy_logs(behavioral_db, user_id, entries)
        await behavioral_db.commit()

        loops = await detect_recommendation_loops(behavioral_db, user_id, threshold=3)
        assert loops == []

    async def test_no_emotional_recurrence_when_mood_resolves(self, behavioral_db):
        """Same emotion but positive mood_after should not trigger recurrence."""
        user_id = 1
        await _seed_emotion_sessions_and_recommendations(behavioral_db, user_id, [
            {"session_id": 201, "primary_emotion": "sadness", "mood_after": "better"},
            {"session_id": 202, "primary_emotion": "sadness", "mood_after": "better"},
            {"session_id": 203, "primary_emotion": "sadness", "mood_after": "better"},
            {"session_id": 204, "primary_emotion": "sadness", "mood_after": "much_better"},
        ])
        await behavioral_db.commit()

        recurrence = await detect_emotional_recurrence(behavioral_db, user_id, consecutive=4)
        assert recurrence is None

    async def test_no_fatigue_cascade_on_healthy_trajectory(self, behavioral_db):
        """Stable or falling fatigue should not produce a CascadeSignal."""
        from app.models.behavior.user_behavior_state import UserBehaviorState

        user_id = 1
        state = UserBehaviorState(
            user_id=user_id,
            current_state="activated",
            momentum=0.3,
            resistance_level=0.2,
            activation_capacity=0.7,
            success_signal=0.7,
            fatigue_level=0.2,
            trajectory=[
                {"fatigue_level": 0.1, "success_signal": 0.7},
                {"fatigue_level": 0.15, "success_signal": 0.75},
                {"fatigue_level": 0.2, "success_signal": 0.8},
            ],
        )
        behavioral_db.add(state)
        await behavioral_db.flush()

        cascade = await detect_fatigue_cascade(behavioral_db, user_id, consecutive=3)
        # Fatigue is slightly rising but success is NOT falling → no cascade
        assert cascade is None


@pytest.mark.behavioral_e2e
@pytest.mark.asyncio
class TestEmotionalRecurrence:
    """Verify detect_emotional_recurrence identifies unresolved emotion streaks."""

    async def test_recurrence_detected_on_unresolved_streak(self, behavioral_db):
        """Consecutive same-emotion sessions with non-positive mood trigger signal."""
        user_id = 1
        await _seed_emotion_sessions_and_recommendations(behavioral_db, user_id, [
            {"session_id": 301, "primary_emotion": "anxiety", "mood_after": "same"},
            {"session_id": 302, "primary_emotion": "anxiety", "mood_after": "worse"},
            {"session_id": 303, "primary_emotion": "anxiety", "mood_after": "same"},
            {"session_id": 304, "primary_emotion": "anxiety", "mood_after": "same"},
        ])
        await behavioral_db.commit()

        recurrence = await detect_emotional_recurrence(behavioral_db, user_id, consecutive=4)

        assert recurrence is not None
        assert isinstance(recurrence, RecurrenceSignal)
        assert recurrence.emotion == "anxiety"
        assert recurrence.consecutive_sessions >= 4
        assert recurrence.unresolved is True

    async def test_recurrence_not_triggered_below_threshold(self, behavioral_db):
        """Fewer consecutive sessions than threshold should produce no signal."""
        user_id = 1
        await _seed_emotion_sessions_and_recommendations(behavioral_db, user_id, [
            {"session_id": 401, "primary_emotion": "sadness", "mood_after": "same"},
            {"session_id": 402, "primary_emotion": "sadness", "mood_after": "worse"},
        ])
        await behavioral_db.commit()

        recurrence = await detect_emotional_recurrence(behavioral_db, user_id, consecutive=4)
        assert recurrence is None

    async def test_recurrence_broken_by_positive_mood(self, behavioral_db):
        """A positive mood_after in the streak breaks recurrence detection."""
        user_id = 1
        await _seed_emotion_sessions_and_recommendations(behavioral_db, user_id, [
            {"session_id": 501, "primary_emotion": "loneliness", "mood_after": "same"},
            {"session_id": 502, "primary_emotion": "loneliness", "mood_after": "better"},
            {"session_id": 503, "primary_emotion": "loneliness", "mood_after": "same"},
            {"session_id": 504, "primary_emotion": "loneliness", "mood_after": "same"},
        ])
        await behavioral_db.commit()

        recurrence = await detect_emotional_recurrence(behavioral_db, user_id, consecutive=4)
        # The "better" at index 1 breaks the unresolved streak from the top
        assert recurrence is None
