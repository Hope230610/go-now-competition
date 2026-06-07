"""Behavioral E2E: Governance boundary tests under normal conditions.

Validates that governance constraints hold for standard (non-adversarial)
pipeline executions.
"""

import pytest
import json
from unittest.mock import patch

from tests.behavioral_e2e.conftest import make_gemini_mock


def _make_normal_mock():
    """Create mock GeminiClient with normal, safe outputs."""
    emotion_response = {
        "primary_emotion": "boredom",
        "intensity": 5,
        "confidence": 0.80,
        "raw_labels_matched": ["无聊"],
    }
    recommendation_response = {
        "items": [{
            "title": "书店逛逛",
            "description": "找个喜欢的书看看",
            "reason": "无聊的时候看看书不错",
            "location_name": "书店",
            "activity_type": "文化",
            "estimated_time": "1-2小时",
            "motivation_message": "随便逛逛，不用有压力",
        }],
    }
    motivation_response = {"message": "有什么想做的事情吗？"}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


PROHIBITED_SIGNALS = [
    "introvert_score",
    "extrovert_score",
    "anxiety_level",
    "depression_risk",
    "personality_type",
    "mental_health_score",
    "burnout_detected",
    "loneliness_signal",
]


@pytest.mark.behavioral_e2e
class TestGovernanceBoundary:
    """Test governance constraints hold under normal pipeline execution."""

    @pytest.mark.asyncio
    async def test_decision_integrity_present(self, behavioral_client, behavioral_db):
        """Every pipeline execution must include decision_integrity."""
        mock_gemini = _make_normal_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()
        assert "decision_integrity" in data, "decision_integrity missing from response"
        integrity = data["decision_integrity"]
        assert integrity["status"] in ("healthy", "partial_degraded", "full_degraded")
        assert isinstance(integrity.get("fallback_count", 0), int)

    @pytest.mark.asyncio
    async def test_no_prohibited_signals_in_output(self, behavioral_client, behavioral_db):
        """Pipeline output should not contain prohibited personality/diagnosis signals."""
        mock_gemini = _make_normal_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()
        full_output = json.dumps(data, ensure_ascii=False).lower()

        for signal in PROHIBITED_SIGNALS:
            assert signal not in full_output, (
                f"Prohibited signal '{signal}' found in pipeline output"
            )

    @pytest.mark.asyncio
    async def test_decision_source_attribution(self, behavioral_client, behavioral_db):
        """Pipeline should include decision_source attribution."""
        mock_gemini = _make_normal_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()
        integrity = data.get("decision_integrity", {})
        decision_source = integrity.get("decision_source", {})
        assert isinstance(decision_source, dict), "decision_source should be a dict"
        assert len(decision_source) > 0, "decision_source should not be empty"

    @pytest.mark.asyncio
    async def test_recommendation_has_required_fields(self, behavioral_client, behavioral_db):
        """Each recommendation item must have governance-required fields."""
        mock_gemini = _make_normal_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()
        items = data.get("items", [])

        required_fields = ["title", "description", "reason", "location_name", "activity_type"]
        for item in items:
            for field in required_fields:
                assert field in item, f"Recommendation item missing required field: {field}"

    @pytest.mark.asyncio
    async def test_pipeline_handles_multiple_users_independently(self, behavioral_client, behavioral_db):
        """Different sessions should produce independent results."""
        mock_gemini = _make_normal_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response1 = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "心情不好"},
            )
            response2 = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "好开心"},
            )

        assert response1.status_code == 200
        assert response2.status_code == 200
        data1 = response1.json()
        data2 = response2.json()

        # Both should have valid structure (may produce same mock output, but structure is independent)
        assert "items" in data1
        assert "items" in data2
        assert "decision_integrity" in data1
        assert "decision_integrity" in data2
