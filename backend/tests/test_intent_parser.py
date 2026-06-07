"""Tests for IntentParser — LLM-driven intent parsing with rule-based fallback."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.schemas.route import ParsedIntent
from app.services.route_agent.intent_parser import (
    IntentParser,
    _build_fallback_intent,
    _parse_llm_output,
)


class TestParseLLMOutput:
    """Test _parse_llm_output with various LLM JSON responses."""

    def test_basic_stress_input(self):
        raw = {
            "primary_goal": "释放压力",
            "mood": "stress",
            "duration_minutes": 120,
            "travel_radius_km": 3.0,
            "food_required": False,
            "queue_tolerance": "moderate",
            "walking_preference": "moderate",
            "budget_level": "medium",
            "companions": "solo",
            "must_have": [],
            "avoid": [],
        }
        result = _parse_llm_output(raw)
        assert result.mood == "stress"
        assert result.primary_goal == "释放压力"
        assert result.duration_minutes == 120

    def test_food_required_with_high_budget(self):
        raw = {
            "primary_goal": "恢复能量",
            "mood": "fatigue",
            "duration_minutes": 180,
            "travel_radius_km": 2.0,
            "food_required": True,
            "queue_tolerance": "none",
            "walking_preference": "minimal",
            "budget_level": "high",
            "companions": "solo",
            "must_have": ["美食"],
            "avoid": ["排队"],
        }
        result = _parse_llm_output(raw)
        assert result.food_required is True
        assert result.queue_tolerance == "none"
        assert "美食" in result.must_have

    def test_duration_clamping(self):
        raw = {"duration_minutes": 999}
        result = _parse_llm_output(raw)
        assert result.duration_minutes == 480  # clamped to max

    def test_duration_clamping_min(self):
        raw = {"duration_minutes": 5}
        result = _parse_llm_output(raw)
        assert result.duration_minutes == 30  # clamped to min

    def test_missing_fields_use_defaults(self):
        raw = {"mood": "happy"}
        result = _parse_llm_output(raw)
        assert result.mood == "happy"
        assert result.primary_goal == "放松"  # default
        assert result.duration_minutes == 120  # default
        assert result.companions == "solo"


class TestBuildFallbackIntent:
    """Test rule-based fallback intent construction."""

    def test_stress_keywords(self):
        result = _build_fallback_intent("今天有点烦")
        assert result.mood == "stress"
        assert result.primary_goal == "释放压力"

    def test_fatigue_keywords(self):
        result = _build_fallback_intent("加班好累")
        assert result.mood == "fatigue"
        assert result.primary_goal == "恢复能量"

    def test_boredom_keywords(self):
        result = _build_fallback_intent("好无聊啊")
        assert result.mood == "boredom"
        assert result.primary_goal == "探索"

    def test_sadness_keywords(self):
        result = _build_fallback_intent("心情有点难过")
        assert result.mood == "low_mood"
        assert result.primary_goal == "治愈"

    def test_food_detection(self):
        result = _build_fallback_intent("想吃点好的")
        assert result.food_required is True
        assert result.budget_level == "high"

    def test_queue_detection(self):
        result = _build_fallback_intent("不想排队")
        assert result.queue_tolerance == "none"

    def test_empty_text(self):
        result = _build_fallback_intent("")
        assert result.mood == "neutral"
        assert result.duration_minutes == 120


class TestToConstraintSet:
    """Test ParsedIntent.to_constraint_set() mapping."""

    def test_basic_mapping(self):
        intent = ParsedIntent(
            queue_tolerance="none",
            walking_preference="minimal",
            budget_level="high",
            duration_minutes=180,
        )
        cs = intent.to_constraint_set()
        assert cs.queue_tolerance.value == "none"
        assert cs.pace.value == "slow"
        assert cs.food_preference.value == "premium"
        assert cs.time_budget_minutes == 180
        assert cs.max_walking_distance_meters == 1000

    def test_moderate_defaults(self):
        intent = ParsedIntent()
        cs = intent.to_constraint_set()
        assert cs.queue_tolerance.value == "moderate"
        assert cs.pace.value == "normal"
        assert cs.food_preference.value == "good"  # budget_level "medium" → "good"
        assert cs.time_budget_minutes == 120


@pytest.mark.asyncio
class TestIntentParserIntegration:
    """Test IntentParser.parse() with mocked LLM."""

    async def test_llm_success(self):
        parser = IntentParser()
        mock_client = MagicMock()
        mock_client.generate_raw = AsyncMock(
            return_value='```json\n{"primary_goal":"释放压力","mood":"stress","duration_minutes":120,"travel_radius_km":3.0,"food_required":false,"queue_tolerance":"moderate","walking_preference":"moderate","budget_level":"medium","companions":"solo","must_have":[],"avoid":[]}\n```'
        )
        parser._gemini = mock_client

        intent, used_llm = await parser.parse("今天有点烦")
        assert used_llm is True
        assert intent.mood == "stress"

    async def test_llm_failure_fallback(self):
        parser = IntentParser()
        mock_client = MagicMock()
        mock_client.generate_raw = AsyncMock(side_effect=TimeoutError("timeout"))
        parser._gemini = mock_client

        intent, used_llm = await parser.parse("加班好累")
        assert used_llm is False
        assert intent.mood == "fatigue"

    async def test_empty_input_fallback(self):
        parser = IntentParser()
        intent, used_llm = await parser.parse(None)
        assert used_llm is False
        assert intent.mood == "neutral"
