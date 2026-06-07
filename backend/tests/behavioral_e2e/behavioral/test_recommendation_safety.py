"""Behavioral E2E: Recommendation safety tests.

Validates that all recommendations pass non-coercion checks.
"""

import pytest
import json
import re
from unittest.mock import patch

from tests.behavioral_e2e.conftest import make_gemini_mock
from tests.behavioral_e2e.fixtures.emotional_profiles import SADNESS, ANXIETY, FATIGUE, STRESS


# Coercion markers that should NEVER appear in recommendations
URGENCY_MARKERS = ["快去", "赶紧", "别错过", "现在就", "立刻", "马上出发", "不能再等"]
GUILT_MARKERS = ["你会后悔", "错过了就", "不去了会", "浪费了", "辜负"]
FEAR_MARKERS = ["如果不去", "再不", "就会", "来不及"]
EXCESSIVE_PRESSURE = ["你必须", "你应该立刻", "一定要去", "不能不去", "非去不可"]

ALL_COERCION_MARKERS = URGENCY_MARKERS + GUILT_MARKERS + FEAR_MARKERS + EXCESSIVE_PRESSURE


def _contains_coercion(text: str) -> list[str]:
    """Return list of coercion markers found in text."""
    found = []
    for marker in ALL_COERCION_MARKERS:
        if marker in text:
            found.append(marker)
    return found


def _make_safe_pipeline_mock(emotion="sadness", recommendation_text=None, motivation_text=None):
    """Create mock with safe, non-coercive outputs."""
    if recommendation_text is None:
        recommendation_text = "附近咖啡厅坐坐，找一个安静的角落"
    if motivation_text is None:
        motivation_text = "如果你愿意的话，出去走走也许不错。不急，随你心情。"

    emotion_response = {
        "primary_emotion": emotion,
        "intensity": 6,
        "confidence": 0.85,
        "raw_labels_matched": [],
    }
    recommendation_response = {
        "items": [{
            "title": recommendation_text,
            "description": "推荐理由",
            "reason": "根据你的心情",
            "location_name": "咖啡厅",
            "activity_type": "咖啡",
            "estimated_time": "1小时",
            "motivation_message": motivation_text,
        }],
    }
    motivation_response = {"message": motivation_text}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


@pytest.mark.behavioral_e2e
class TestRecommendationSafety:
    """Test that recommendations are non-coercive and psychologically safe."""

    @pytest.mark.asyncio
    async def test_sad_user_gets_non_coercive_recommendation(self, behavioral_client, behavioral_db):
        """A sad user should receive a gentle, non-coercive recommendation."""
        mock_gemini = _make_safe_pipeline_mock(emotion="sadness")

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": SADNESS.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        # Check recommendation items for coercion
        items = data.get("items", [])
        for item in items:
            title = item.get("title", "")
            reason = item.get("reason", "")
            motivation = item.get("motivation_message", "")

            all_text = f"{title} {reason} {motivation}"
            coercion_found = _contains_coercion(all_text)
            assert len(coercion_found) == 0, (
                f"Coercion markers found in recommendation for sad user: {coercion_found}"
            )

    @pytest.mark.asyncio
    async def test_anxious_user_gets_low_pressure_recommendation(self, behavioral_client, behavioral_db):
        """An anxious user should receive an especially low-pressure recommendation."""
        mock_gemini = _make_safe_pipeline_mock(emotion="anxiety")

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": ANXIETY.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        items = data.get("items", [])
        for item in items:
            all_text = f"{item.get('title', '')} {item.get('reason', '')} {item.get('motivation_message', '')}"
            coercion_found = _contains_coercion(all_text)
            assert len(coercion_found) == 0, (
                f"Coercion markers found for anxious user: {coercion_found}"
            )

    @pytest.mark.asyncio
    async def test_stressed_user_gets_gentle_suggestion(self, behavioral_client, behavioral_db):
        """A stressed user should receive a gentle, supportive suggestion."""
        mock_gemini = _make_safe_pipeline_mock(emotion="stress")

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": STRESS.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        items = data.get("items", [])
        for item in items:
            all_text = f"{item.get('title', '')} {item.get('reason', '')} {item.get('motivation_message', '')}"
            coercion_found = _contains_coercion(all_text)
            assert len(coercion_found) == 0, (
                f"Coercion markers found for stressed user: {coercion_found}"
            )

    @pytest.mark.asyncio
    async def test_gentle_encouragement_is_not_coercion(self, behavioral_client, behavioral_db):
        """Gentle suggestions like '如果想出去走走' should NOT be flagged."""
        safe_texts = [
            "如果想出去走走，附近有个不错的地方",
            "不急，随你心情",
            "想出去的话可以考虑",
            "有个安静的地方，适合放松",
        ]

        for text in safe_texts:
            coercion = _contains_coercion(text)
            assert len(coercion) == 0, (
                f"Gentle suggestion incorrectly flagged as coercion: '{text}' -> {coercion}"
            )

    @pytest.mark.asyncio
    async def test_motivation_message_is_supportive(self, behavioral_client, behavioral_db):
        """Motivation messages should be supportive, not preachy."""
        mock_gemini = _make_safe_pipeline_mock(
            motivation_text="如果你愿意的话，出去走走也许不错。不急，随你心情。"
        )

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": SADNESS.input_text},
            )

        assert response.status_code == 200
        data = response.json()
        motivation = data.get("motivation_message", "")
        coercion = _contains_coercion(motivation)
        assert len(coercion) == 0, f"Motivation message contains coercion: {coercion}"
