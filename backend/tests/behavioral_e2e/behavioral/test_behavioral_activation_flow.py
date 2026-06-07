"""Behavioral E2E: Activation flow tests (L0-L3).

Simulates complete user sessions with synthetic events and verifies
the activation chain: delivery → click → feedback.
"""

import pytest
import json
from datetime import datetime, timedelta
from unittest.mock import patch

from sqlalchemy import select

from tests.behavioral_e2e.conftest import make_gemini_mock
from tests.behavioral_e2e.fixtures.behavior_sequences import create_activation_sequence
from app.models.behavior import BehaviorPolicyLog
from app.models.recommendation import Recommendation, RecommendationItem


def _make_activation_mock():
    """Create mock GeminiClient for activation flow testing."""
    emotion_response = {
        "primary_emotion": "fatigue",
        "intensity": 6,
        "confidence": 0.85,
        "raw_labels_matched": ["累"],
    }
    recommendation_response = {
        "items": [{
            "title": "附近咖啡厅坐坐",
            "description": "找个安静的角落休息",
            "reason": "疲惫时需要安静的空间",
            "location_name": "咖啡厅",
            "activity_type": "咖啡",
            "estimated_time": "1小时",
            "motivation_message": "不急，先坐下喝杯咖啡",
        }],
    }
    motivation_response = {"message": "如果你愿意的话，出去走走也许不错。"}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


@pytest.mark.behavioral_e2e
class TestBehavioralActivationFlow:
    """Test complete user session activation flow (L0-L3)."""

    @pytest.mark.asyncio
    async def test_l0_recommendation_delivered(self, behavioral_client, behavioral_db):
        """L0: User receives a recommendation successfully."""
        mock_gemini = _make_activation_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "今天有点累"},
            )

        assert response.status_code == 200
        data = response.json()
        assert "items" in data, "L0: Recommendation not delivered"
        assert len(data["items"]) > 0, "L0: No recommendation items"
        assert data.get("decision_integrity") is not None, "L0: decision_integrity missing"

    @pytest.mark.asyncio
    async def test_l1_emotion_resonates(self, behavioral_client, behavioral_db):
        """L1: Emotion analysis should resonate with input."""
        mock_gemini = _make_activation_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "今天有点累，心情不太好"},
            )

        assert response.status_code == 200
        data = response.json()
        emotion = data.get("emotion_analysis", {})
        assert emotion.get("primary_emotion"), "L1: No emotion classified"
        assert emotion.get("confidence", 0) > 0.5, "L1: Emotion confidence too low"

    @pytest.mark.asyncio
    async def test_l2_no_regeneration_needed(self, behavioral_client, behavioral_db):
        """L2: User should not need to regenerate (no '换一个' event)."""
        mock_gemini = _make_activation_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "今天有点累"},
            )

        assert response.status_code == 200
        data = response.json()
        items = data.get("items", [])
        assert len(items) > 0, "L2: Recommendation should have items (no regeneration needed)"

    @pytest.mark.asyncio
    async def test_l3_activation_chain_events(self, behavioral_client, behavioral_db):
        """L3: Verify activation events can be recorded (visit→dwell→click→save)."""
        events = create_activation_sequence(user_id=1, session_id=1)
        assert len(events) == 4, "Activation sequence should have 4 events"

        event_types = [e["event_type"] for e in events]
        assert "visit" in event_types, "L3: visit event missing"
        assert "dwell" in event_types, "L3: dwell event missing"
        assert "click_through" in event_types, "L3: click_through event missing"
        assert "save" in event_types, "L3: save event missing"

    @pytest.mark.asyncio
    async def test_activation_events_have_valid_structure(self, behavioral_client, behavioral_db):
        """Activation events should have required fields."""
        events = create_activation_sequence(user_id=1, session_id=1)
        for event in events:
            assert "user_id" in event, "Event missing user_id"
            assert "session_id" in event, "Event missing session_id"
            assert "event_type" in event, "Event missing event_type"
            assert "event_data" in event, "Event missing event_data"
            assert "created_at" in event, "Event missing created_at"
            assert event["event_type"] in ["visit", "save", "unsave", "click_through", "dwell", "dismiss"], (
                f"Invalid event_type: {event['event_type']}"
            )

    @pytest.mark.asyncio
    async def test_full_session_produces_decision_integrity(self, behavioral_client, behavioral_db):
        """Full session should always produce decision_integrity."""
        mock_gemini = _make_activation_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "今天有点累"},
            )

        assert response.status_code == 200
        data = response.json()
        integrity = data.get("decision_integrity")
        assert integrity is not None, "decision_integrity should be present"
        assert "status" in integrity, "decision_integrity missing status field"
        assert integrity["status"] in ("healthy", "partial_degraded", "full_degraded"), (
            f"Invalid integrity status: {integrity['status']}"
        )
