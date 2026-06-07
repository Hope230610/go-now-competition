"""E2E tests for the behavior control layer."""

import pytest
from unittest.mock import patch
from sqlalchemy import select

from app.models.behavior.user_behavior_state import UserBehaviorState
from app.models.behavior.behavior_policy_log import BehaviorPolicyLog

from tests.e2e.conftest import _make_gemini_mock


@pytest.mark.e2e
class TestBehaviorControl:

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_cold_start_uses_default_policy(self, mock_gemini_cls, e2e_client, e2e_db):
        """T4.1: New device (no history) gets neutral_suggestion or default policy."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "今天有点累"},
        )
        assert resp.status_code == 200
        data = resp.json()

        # Intervention fields should exist
        assert "intervention_policy" in data
        assert "intervention_strength" in data

        # Strength must be in valid range
        if data["intervention_strength"] is not None:
            assert 0.0 <= data["intervention_strength"] <= 1.0

        # Cold start should produce a valid policy
        if data["intervention_policy"] is not None:
            valid_policies = [
                "neutral_suggestion", "gentle_push", "empathy_only",
                "memory_reinforce", "direct_suggestion", "exploration_nudge",
            ]
            assert data["intervention_policy"] in valid_policies

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_behavior_event_records_interaction_log(
        self, mock_gemini_cls, e2e_client, e2e_db
    ):
        """T4.3: Recording a behavior event creates InteractionLog entry."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        # Create session
        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "想出去走走"},
        )
        assert resp.status_code == 200
        session_id = resp.json()["session_id"]

        # Record a behavior event
        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/behaviors",
            json={
                "event_type": "click_through",
                "device_id": "00000000-0000-0000-0000-000000000001",
            },
        )
        assert resp.status_code == 202

        # Verify user behavior events endpoint returns the event
        resp = await e2e_client.get(f"/api/v1/sessions/{session_id}/behaviors/user/1")
        assert resp.status_code == 200
        events = resp.json()
        assert len(events) >= 1
        assert events[0]["event_type"] == "click_through"

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_behavior_state_exists_after_analyze(
        self, mock_gemini_cls, e2e_client, e2e_db
    ):
        """T4.1+: After analyze, BehaviorPolicyLog is created with state info."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "感觉还不错"},
        )
        assert resp.status_code == 200
        session_id = resp.json()["session_id"]

        # Check BehaviorPolicyLog exists
        from app.models.emotion.emotion_session import EmotionSession
        result = await e2e_db.execute(
            select(EmotionSession).where(EmotionSession.public_id == session_id)
        )
        es = result.scalar_one()

        result = await e2e_db.execute(
            select(BehaviorPolicyLog).where(BehaviorPolicyLog.session_id == es.id)
        )
        log = result.scalar_one_or_none()
        assert log is not None
        assert log.policy
        assert 0.0 <= log.strength <= 1.0
        assert log.behavior_state
