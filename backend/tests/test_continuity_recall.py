"""Tests for Continuity Recall — memory enrichment safety and formatting.

Tests the pure computation functions that build memory snippets and filter
outings for recall. These tests do NOT require database access.
"""

import pytest
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace

from app.services.behavior.state_loader import (
    is_recallable_outing,
    build_memory_context,
    format_behavioral_context_for_prompt,
    _compute_time_delta,
)


# ---------------------------------------------------------------------------
# is_recallable_outing — Safety Filter
# ---------------------------------------------------------------------------

class TestIsRecallableOuting:
    """Safety boundary: only positive/neutral outcomes qualify for recall."""

    def test_better_qualifies(self):
        rec = SimpleNamespace(went_outcome=True, mood_after="better")
        assert is_recallable_outing(rec) is True

    def test_much_better_qualifies(self):
        rec = SimpleNamespace(went_outcome=True, mood_after="much_better")
        assert is_recallable_outing(rec) is True

    def test_same_qualifies(self):
        rec = SimpleNamespace(went_outcome=True, mood_after="same")
        assert is_recallable_outing(rec) is True

    def test_worse_excluded(self):
        rec = SimpleNamespace(went_outcome=True, mood_after="worse")
        assert is_recallable_outing(rec) is False

    def test_none_mood_excluded(self):
        rec = SimpleNamespace(went_outcome=True, mood_after=None)
        assert is_recallable_outing(rec) is False

    def test_went_out_false_excluded(self):
        rec = SimpleNamespace(went_outcome=False, mood_after="better")
        assert is_recallable_outing(rec) is False

    def test_went_out_none_excluded(self):
        rec = SimpleNamespace(went_outcome=None, mood_after="better")
        assert is_recallable_outing(rec) is False

    def test_none_recommendation_excluded(self):
        assert is_recallable_outing(None) is False


# ---------------------------------------------------------------------------
# build_memory_context — Snippet Formatting
# ---------------------------------------------------------------------------

class TestBuildContext:
    """Memory snippet should be a formatted string, not structured data."""

    def _make_outing(self, mood_after="better", days_ago=3, location="滨江公园", activity="walk"):
        feedback_at = datetime.now(timezone.utc) - timedelta(days=days_ago)
        meta = {}
        if location:
            meta["location_name"] = location
        if activity:
            meta["activity_type"] = activity
        return SimpleNamespace(
            went_outcome=True,
            mood_after=mood_after,
            feedback_at=feedback_at,
            items=[SimpleNamespace(metadata_=meta)],
        )

    def _make_emotion(self, primary_emotion="anxious"):
        return SimpleNamespace(primary_emotion=primary_emotion)

    def test_returns_string_not_dict(self):
        rec = self._make_outing()
        emotion = self._make_emotion()
        result = build_memory_context(rec, emotion)
        assert isinstance(result, str)
        assert result.startswith("[Memory]")

    def test_contains_emotion(self):
        rec = self._make_outing()
        emotion = self._make_emotion(primary_emotion="tired")
        result = build_memory_context(rec, emotion)
        assert "tired" in result

    def test_contains_location(self):
        rec = self._make_outing(location="武康路咖啡馆")
        emotion = self._make_emotion()
        result = build_memory_context(rec, emotion)
        assert "武康路咖啡馆" in result

    def test_fallback_to_activity_type(self):
        rec = self._make_outing(location=None, activity="cafe")
        emotion = self._make_emotion()
        result = build_memory_context(rec, emotion)
        assert "cafe" in result
        assert "武康" not in result

    def test_no_items_fallback(self):
        rec = self._make_outing()
        rec.items = []
        emotion = self._make_emotion()
        result = build_memory_context(rec, emotion)
        assert "walk" in result

    def test_none_recommendation_returns_none(self):
        emotion = self._make_emotion()
        assert build_memory_context(None, emotion) is None

    def test_none_emotion_returns_none(self):
        rec = self._make_outing()
        assert build_memory_context(rec, None) is None

    def test_worse_outing_returns_none(self):
        rec = self._make_outing(mood_after="worse")
        emotion = self._make_emotion()
        assert build_memory_context(rec, emotion) is None

    def test_same_outing_returns_snippet(self):
        rec = self._make_outing(mood_after="same")
        emotion = self._make_emotion()
        result = build_memory_context(rec, emotion)
        assert result is not None
        assert "same" in result.lower() or "about the same" in result

    def test_outcome_narrative_better(self):
        rec = self._make_outing(mood_after="better")
        emotion = self._make_emotion()
        result = build_memory_context(rec, emotion)
        assert "felt better" in result

    def test_outcome_narrative_much_better(self):
        rec = self._make_outing(mood_after="much_better")
        emotion = self._make_emotion()
        result = build_memory_context(rec, emotion)
        assert "felt much better" in result


# ---------------------------------------------------------------------------
# format_behavioral_context_for_prompt — Enrichment
# ---------------------------------------------------------------------------

class TestFormatBehavioralContext:
    """Verify string-appended memory and cold-start neutral phrase."""

    def _base_context(self):
        return {
            "current_state": "struggling",
            "momentum_direction": "downward",
            "recent_patterns": ["avoidance"],
            "success_signal": 0.3,
        }

    def test_no_memory_gets_neutral_phrase(self):
        ctx = self._base_context()
        result = format_behavioral_context_for_prompt(ctx, memory_snippet="")
        assert "最近几天你主要在处理日常状态。" in result
        assert "[Memory]" not in result

    def test_with_memory_appended(self):
        ctx = self._base_context()
        memory = "[Memory]\nyesterday, when you felt anxious, you went to the park. You felt better afterward."
        result = format_behavioral_context_for_prompt(ctx, memory_snippet=memory)
        assert "[Memory]" in result
        assert "最近几天你主要在处理日常状态。" not in result

    def test_stats_still_present_with_memory(self):
        ctx = self._base_context()
        memory = "[Memory]\nyesterday, you went for a walk."
        result = format_behavioral_context_for_prompt(ctx, memory_snippet=memory)
        assert "struggling" in result
        assert "downward" in result
        assert "[Memory]" in result

    def test_stats_still_present_without_memory(self):
        ctx = self._base_context()
        result = format_behavioral_context_for_prompt(ctx, memory_snippet="")
        assert "struggling" in result
        assert "downward" in result
        assert "最近几天你主要在处理日常状态。" in result

    def test_empty_context_returns_empty(self):
        result = format_behavioral_context_for_prompt({}, memory_snippet="")
        assert result == ""

    def test_neutral_phrase_is_not_personalized(self):
        """Cold-start phrase must be identical for all users."""
        ctx = self._base_context()
        result1 = format_behavioral_context_for_prompt(ctx, memory_snippet="")
        result2 = format_behavioral_context_for_prompt(ctx, memory_snippet="")
        # Both should contain the exact same neutral phrase
        assert "最近几天你主要在处理日常状态。" in result1
        assert "最近几天你主要在处理日常状态。" in result2

    def test_memory_is_string_not_dict_key(self):
        """HARD RULE: memory_snippet must NOT be a key in behavioral_context dict."""
        ctx = self._base_context()
        assert "memory_snippet" not in ctx
        memory = "[Memory]\nyesterday."
        result = format_behavioral_context_for_prompt(ctx, memory_snippet=memory)
        # Result is flat string, no JSON/dict structure visible
        assert isinstance(result, str)
        assert "{" not in result.split("[Memory]")[1] if "[Memory]" in result else True


# ---------------------------------------------------------------------------
# _compute_time_delta — Time Calculation
# ---------------------------------------------------------------------------

class TestComputeTimeDelta:
    def test_today(self):
        now = datetime.now(timezone.utc)
        assert _compute_time_delta(now) == "today"

    def test_yesterday(self):
        d = datetime.now(timezone.utc) - timedelta(days=1)
        assert _compute_time_delta(d) == "yesterday"

    def test_three_days(self):
        d = datetime.now(timezone.utc) - timedelta(days=3)
        assert _compute_time_delta(d) == "3 days ago"

    def test_ten_days(self):
        d = datetime.now(timezone.utc) - timedelta(days=10)
        assert _compute_time_delta(d) == "about a week ago"

    def test_none_returns_recently(self):
        assert _compute_time_delta(None) == "recently"
