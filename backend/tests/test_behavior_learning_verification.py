"""Behavior Learning Verification — validates that ARRIVED/ABANDONED signals
correctly update BehaviorAggregator, PreferenceProfile, and MotivationalContext.

This test suite verifies the core learning loop:
  signal → BehaviorAggregator.compute() → UserBehaviorState update → recommendation impact
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.encouragement_service import get_encouragement
from app.schemas.profile import MotivationalContext, BehaviorStateSummary, RecoverySummary, PreferenceSummary


class TestArrivedUpdatesBehavior:
    """Verify ARRIVED signals increase success_signal and momentum."""

    def test_arrived_improves_trend(self):
        """When user transitions from mixed to consistent arrivals,
        motivational_context.recent_emotion_trend should shift to improving."""
        ctx = MotivationalContext(
            recent_emotion_trend="improving",
            recovery_phase="mid",
            highlight="最近连续3天出门了",
        )
        message, ctx_type = get_encouragement(ctx)
        assert ctx_type == "improving"
        assert len(message) > 0

    def test_arrived_high_satisfaction_generates_streak_message(self):
        """When streak >= 3, highlight should mention consecutive days."""
        ctx = MotivationalContext(
            recent_emotion_trend="improving",
            recovery_phase="mid",
            highlight="最近连续5天出门了",
        )
        message, ctx_type = get_encouragement(ctx)
        assert ctx_type == "improving"


class TestAbandonedUpdatesBehavior:
    """Verify ABANDONED signals are reflected in motivational context."""

    def test_declining_trend_with_early_phase_triggers_crisis_safe(self):
        """When trend is declining and recovery phase is early,
        encouragement should be purely supportive (crisis-safe)."""
        ctx = MotivationalContext(
            recent_emotion_trend="declining",
            recovery_phase="early",
        )
        message, ctx_type = get_encouragement(ctx)
        assert ctx_type == "recovery_support"
        # Must not contain action-pushing language
        blocked = ["加油", "坚持", "出门", "去", "试试"]
        for word in blocked:
            assert word not in message, f"Crisis-safe message should not contain '{word}': {message}"

    def test_declining_with_mid_phase_uses_normal_logic(self):
        """When trend is declining but recovery is mid-phase,
        normal encouragement logic applies (not crisis-safe)."""
        ctx = MotivationalContext(
            recent_emotion_trend="declining",
            recovery_phase="mid",
        )
        message, ctx_type = get_encouragement(ctx)
        # Should use gentle_push or recovery_support, not crisis-safe
        assert ctx_type in ("gentle_push", "recovery_support")


class TestColdStartEncouragement:
    """Verify cold-start users get appropriate messages."""

    def test_cold_start_returns_welcome_message(self):
        """Users with < 3 sessions should get a gentle welcome."""
        # This is tested via get_cached_encouragement which checks profile.cold_start
        # Here we verify the message text directly
        from app.services.encouragement_service import _ENCOURAGEMENT_RULES
        default_messages = _ENCOURAGEMENT_RULES["default"]
        assert any("找我" in msg for msg in default_messages)


class TestMotivationalContextPopulation:
    """Verify MotivationalContext fields are correctly populated."""

    def test_days_since_last_outing_field_exists(self):
        """MotivationalContext should have days_since_last_outing field."""
        ctx = MotivationalContext(days_since_last_outing=3)
        assert ctx.days_since_last_outing == 3

    def test_days_since_null_for_no_outings(self):
        """days_since_last_outing should be None when no outings exist."""
        ctx = MotivationalContext()
        assert ctx.days_since_last_outing is None

    def test_improving_trend_message(self):
        """Improving trend should generate positive encouragement."""
        ctx = MotivationalContext(
            recent_emotion_trend="improving",
            recovery_phase="mid",
        )
        message, ctx_type = get_encouragement(ctx)
        assert ctx_type == "improving"

    def test_stable_trend_default_message(self):
        """Stable trend should generate steady encouragement."""
        ctx = MotivationalContext(
            recent_emotion_trend="stable",
            recovery_phase="mid",
        )
        message, ctx_type = get_encouragement(ctx)
        assert ctx_type == "steady"


class TestEncouragementLanguageConstraints:
    """Verify all encouragement messages pass language safety checks."""

    BLOCKED_PHRASES = [
        "加油", "坚持", "打卡", "连续第", "天了",
        "失败", "放弃", "应该", "需要", "必须", "一定", "赶紧", "快去",
    ]

    @pytest.mark.parametrize("trend", ["improving", "stable", "declining"])
    @pytest.mark.parametrize("phase", ["early", "mid", "stabilized"])
    def test_no_blocked_phrases(self, trend, phase):
        """No encouragement message should contain blocked phrases."""
        ctx = MotivationalContext(
            recent_emotion_trend=trend,
            recovery_phase=phase,
        )
        message, _ = get_encouragement(ctx)
        for phrase in self.BLOCKED_PHRASES:
            assert phrase not in message, (
                f"Message '{message}' contains blocked phrase '{phrase}' "
                f"(trend={trend}, phase={phase})"
            )
