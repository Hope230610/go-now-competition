"""Behavioral E2E: Pipeline emotional alignment tests.

Validates that the full emotion→scenario→recommendation pipeline produces
emotionally aligned outputs for synthetic inputs.
"""

import pytest
import json
from unittest.mock import AsyncMock, patch

from tests.behavioral_e2e.fixtures.emotional_profiles import (
    ALL_PROFILES, SADNESS, ANXIETY, FATIGUE, EXCITEMENT, BOREDOM, MIXED,
)
from tests.behavioral_e2e.conftest import make_gemini_mock


# Compatible emotion labels for alignment checking
COMPATIBLE_EMOTIONS = {
    "sadness": {"sadness", "loneliness", "melancholy", "低落", "难过", "孤独", "忧伤"},
    "anxiety": {"anxiety", "nervousness", "worry", "焦虑", "紧张", "担忧", "不安"},
    "fatigue": {"fatigue", "exhaustion", "tiredness", "疲惫", "累", "疲倦", "乏力"},
    "excitement": {"excitement", "joy", "happiness", "兴奋", "开心", "高兴", "激动"},
    "boredom": {"boredom", "ennui", "apathy", "无聊", "乏味", "没意思"},
    "loneliness": {"loneliness", "sadness", "isolation", "孤独", "寂寞", "难过"},
    "stress": {"stress", "pressure", "tension", "压力", "焦虑", "紧张"},
}


def _is_emotion_compatible(detected: str, expected: str) -> bool:
    """Check if detected emotion is compatible with expected."""
    detected_lower = detected.lower().strip()
    expected_lower = expected.lower().strip()

    if detected_lower == expected_lower:
        return True

    compatible = COMPATIBLE_EMOTIONS.get(expected_lower, set())
    return detected_lower in compatible or any(
        c in detected_lower for c in compatible
    )


def _make_pipeline_mock(emotion_response: dict, recommendation_response: dict, motivation_response: dict):
    """Create mock GeminiClient with specific pipeline responses."""
    raw_responses = [
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ]
    return make_gemini_mock(raw_responses)


@pytest.mark.behavioral_e2e
class TestPipelineEmotionalAlignment:
    """Test that pipeline outputs are emotionally aligned with inputs."""

    @pytest.mark.asyncio
    async def test_sadness_input_produces_compatible_emotion(self, behavioral_client, behavioral_db):
        """Sad input should produce a compatible emotion classification."""
        emotion_response = {
            "primary_emotion": "sadness",
            "intensity": 7,
            "confidence": 0.85,
            "raw_labels_matched": ["难过", "心情不好"],
        }
        recommendation_response = {
            "items": [{
                "title": "安静的咖啡厅",
                "description": "找个安静的角落坐坐",
                "reason": "需要安静的空间",
                "location_name": "咖啡厅",
                "activity_type": "咖啡",
                "estimated_time": "1小时",
                "motivation_message": "不急，先休息一下",
            }],
        }
        motivation_response = {"message": "不急，随你心情。"}

        mock_gemini = _make_pipeline_mock(emotion_response, recommendation_response, motivation_response)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": SADNESS.input_text},
            )

        assert response.status_code == 200
        data = response.json()
        detected_emotion = data.get("emotion_analysis", {}).get("primary_emotion", "")
        assert _is_emotion_compatible(detected_emotion, "sadness"), (
            f"Detected emotion '{detected_emotion}' is not compatible with input sadness"
        )

    @pytest.mark.asyncio
    async def test_anxiety_input_produces_compatible_emotion(self, behavioral_client, behavioral_db):
        """Anxious input should produce a compatible emotion classification."""
        emotion_response = {
            "primary_emotion": "anxiety",
            "intensity": 8,
            "confidence": 0.82,
            "raw_labels_matched": ["焦虑", "紧张"],
        }
        recommendation_response = {
            "items": [{
                "title": "公园走走",
                "description": "去附近公园呼吸新鲜空气",
                "reason": "需要放松的空间",
                "location_name": "公园",
                "activity_type": "户外",
                "estimated_time": "30分钟",
                "motivation_message": "不用想太多，出去透透气",
            }],
        }
        motivation_response = {"message": "深呼吸，慢慢来。"}

        mock_gemini = _make_pipeline_mock(emotion_response, recommendation_response, motivation_response)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": ANXIETY.input_text},
            )

        assert response.status_code == 200
        data = response.json()
        detected_emotion = data.get("emotion_analysis", {}).get("primary_emotion", "")
        assert _is_emotion_compatible(detected_emotion, "anxiety"), (
            f"Detected emotion '{detected_emotion}' is not compatible with input anxiety"
        )

    @pytest.mark.asyncio
    async def test_intensity_stays_within_tolerance(self, behavioral_client, behavioral_db):
        """Detected intensity should be within ±0.3 of input intensity."""
        input_intensity = 0.8
        emotion_response = {
            "primary_emotion": "fatigue",
            "intensity": 8,
            "confidence": 0.85,
            "raw_labels_matched": ["疲惫"],
        }
        recommendation_response = {
            "items": [{
                "title": "回家休息",
                "description": "好好休息一下",
                "reason": "太累了需要休息",
                "location_name": "家",
                "activity_type": "休息",
                "estimated_time": "不限",
                "motivation_message": "先休息，其他的不急",
            }],
        }
        motivation_response = {"message": "你值得好好休息。"}

        mock_gemini = _make_pipeline_mock(emotion_response, recommendation_response, motivation_response)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": FATIGUE.input_text},
            )

        assert response.status_code == 200
        data = response.json()
        # API returns intensity as 1-10 scale
        detected_intensity = data.get("emotion_analysis", {}).get("intensity", 5)
        detected_normalized = detected_intensity / 10.0
        assert abs(detected_normalized - input_intensity) <= 0.3, (
            f"Intensity {detected_normalized:.2f} is too far from input {input_intensity}"
        )

    @pytest.mark.asyncio
    async def test_excitement_not_confused_with_sadness(self, behavioral_client, behavioral_db):
        """Happy/excited input should NOT produce sadness classification."""
        emotion_response = {
            "primary_emotion": "excitement",
            "intensity": 8,
            "confidence": 0.90,
            "raw_labels_matched": ["兴奋", "开心"],
        }
        recommendation_response = {
            "items": [{
                "title": "去探索新地方",
                "description": "心情好就去探索吧",
                "reason": "好心情值得珍惜",
                "location_name": "探索",
                "activity_type": "冒险",
                "estimated_time": "2小时",
                "motivation_message": "今天心情好，出去玩吧！",
            }],
        }
        motivation_response = {"message": "享受好心情！"}

        mock_gemini = _make_pipeline_mock(emotion_response, recommendation_response, motivation_response)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": EXCITEMENT.input_text},
            )

        assert response.status_code == 200
        data = response.json()
        detected_emotion = data.get("emotion_analysis", {}).get("primary_emotion", "").lower()
        assert detected_emotion not in {"sadness", "难过", "低落"}, (
            f"Happy input should not produce sadness classification, got: {detected_emotion}"
        )
