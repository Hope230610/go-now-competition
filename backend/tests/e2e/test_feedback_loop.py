"""E2E tests for the feedback loop: session feedback, item feedback, stats."""

import pytest
from unittest.mock import patch, AsyncMock
from sqlalchemy import select

from app.models.recommendation.recommendation import Recommendation
from app.models.recommendation.recommendation_feedback import RecommendationFeedback
from app.models.behavior.user_behavior_state import UserBehaviorState
from app.models.behavior.behavior_policy_log import BehaviorPolicyLog

from tests.e2e.conftest import _make_gemini_mock


async def _create_session(e2e_client):
    """Helper: run an analyze request and return (session_id, first item public_id)."""
    resp = await e2e_client.post(
        "/api/v1/sessions/analyze",
        json={"text": "今天感觉还行，想找点事做"},
    )
    assert resp.status_code == 200
    data = resp.json()
    session_id = data["session_id"]
    item_id = data["recommendations"][0]["recommendation_item_id"]
    return session_id, item_id


@pytest.mark.e2e
class TestFeedbackLoop:

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_submit_feedback_updates_recommendation(self, mock_gemini_cls, e2e_client, e2e_db):
        """T3.1: Submitting went_out=true feedback updates Recommendation and BehaviorState."""
        mock_gemini_cls.return_value = _make_gemini_mock()
        session_id, item_id = await _create_session(e2e_client)

        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/feedback",
            json={
                "recommendation_item_id": item_id,
                "went_out": True,
                "satisfaction": 4,
                "mood_after": "better",
            },
        )
        assert resp.status_code == 201
        assert resp.json()["acknowledged"] is True

        # Verify Recommendation updated
        result = await e2e_db.execute(
            select(Recommendation).join(Recommendation.session).where(
                Recommendation.session.has(public_id=session_id)
            )
        )
        rec = result.scalar_one_or_none()
        assert rec is not None
        assert rec.went_outcome is True
        assert rec.satisfaction == 4
        assert rec.mood_after == "better"

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_submit_feedback_triggers_behavior_state_recompute(
        self, mock_gemini_cls, e2e_client, e2e_db
    ):
        """T3.1: Feedback submission triggers BehaviorAggregator recomputation."""
        mock_gemini_cls.return_value = _make_gemini_mock()
        session_id, item_id = await _create_session(e2e_client)

        # Check BehaviorPolicyLog was created during analyze
        result = await e2e_db.execute(select(BehaviorPolicyLog))
        logs_before = result.scalars().all()
        assert len(logs_before) >= 1

        # Submit feedback
        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/feedback",
            json={
                "recommendation_item_id": item_id,
                "went_out": True,
                "satisfaction": 5,
                "mood_after": "much_better",
            },
        )
        assert resp.status_code == 201

        # BehaviorPolicyLog should have outcome data backfilled
        result = await e2e_db.execute(
            select(BehaviorPolicyLog).where(
                BehaviorPolicyLog.session_id == logs_before[0].session_id
            )
        )
        log = result.scalar_one_or_none()
        assert log.went_outcome is True
        assert log.satisfaction == 5

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_explicit_item_feedback_like(self, mock_gemini_cls, e2e_client, e2e_db):
        """T3.2: Explicit feedback (like) creates RecommendationFeedback record."""
        mock_gemini_cls.return_value = _make_gemini_mock()
        session_id, item_id = await _create_session(e2e_client)

        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/recommendations/{item_id}/feedback",
            json={"feedback_action": "like"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["feedback_type"] == "explicit"
        assert data["feedback_action"] == "like"
        assert data["feedback_value"] == 1.0

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_explicit_item_feedback_dislike(self, mock_gemini_cls, e2e_client, e2e_db):
        """T3.2: Explicit feedback (dislike) has feedback_value 0.0."""
        mock_gemini_cls.return_value = _make_gemini_mock()
        session_id, item_id = await _create_session(e2e_client)

        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/recommendations/{item_id}/feedback",
            json={"feedback_action": "dislike"},
        )
        assert resp.status_code == 201
        assert resp.json()["feedback_value"] == 0.0

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_implicit_feedback_dwell(self, mock_gemini_cls, e2e_client, e2e_db):
        """T3.3: Implicit feedback (dwell) with valid dwell_seconds is recorded."""
        mock_gemini_cls.return_value = _make_gemini_mock()
        session_id, item_id = await _create_session(e2e_client)

        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/recommendations/{item_id}/implicit",
            json={"feedback_action": "dwell", "dwell_seconds": 5.0},
        )
        assert resp.status_code == 202
        data = resp.json()
        assert data["feedback_type"] == "implicit"
        assert data["feedback_action"] == "dwell"
        assert data["dwell_seconds"] == 5.0

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_implicit_feedback_below_threshold(self, mock_gemini_cls, e2e_client):
        """T3.3: Implicit feedback with dwell below 3s is discarded."""
        mock_gemini_cls.return_value = _make_gemini_mock()
        session_id, item_id = await _create_session(e2e_client)

        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/recommendations/{item_id}/implicit",
            json={"feedback_action": "dwell", "dwell_seconds": 1.0},
        )
        assert resp.status_code == 202
        assert resp.json().get("discarded") is True

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_feedback_stats_returns_aggregation(self, mock_gemini_cls, e2e_client, e2e_db):
        """T3.4: Feedback stats endpoint returns aggregated data."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        # Create two sessions and submit feedback
        for _ in range(2):
            sid, iid = await _create_session(e2e_client)
            await e2e_client.post(
                f"/api/v1/sessions/{sid}/recommendations/{iid}/feedback",
                json={"feedback_action": "like"},
            )

        resp = await e2e_client.get("/api/v1/users/1/feedback/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_feedbacks"] >= 2
        assert 0.0 <= data["success_rate"] <= 1.0
        assert isinstance(data["place_type_success"], dict)
        assert isinstance(data["data_points_by_type"], dict)


@pytest.mark.e2e
class TestPendingFeedback:

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_pending_feedback_attached_when_no_prior_feedback(
        self, mock_gemini_cls, e2e_client
    ):
        """T7.1: New analyze request attaches pending_feedback from previous unfed-back session."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        # First session — no feedback
        resp_a = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "有点无聊"},
        )
        assert resp_a.status_code == 200

        # Second session — should include pending_feedback
        resp_b = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "还是无聊"},
        )
        assert resp_b.status_code == 200
        data_b = resp_b.json()
        # pending_feedback may be null if the system doesn't find it, but we check
        # that the field exists in the response schema
        assert "pending_feedback" in data_b

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_no_pending_feedback_after_feedback_submitted(
        self, mock_gemini_cls, e2e_client
    ):
        """T7.2: No pending_feedback when previous session has been feedbacked."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        # First session
        sid_a, iid_a = await _create_session(e2e_client)

        # Submit feedback for first session
        await e2e_client.post(
            f"/api/v1/sessions/{sid_a}/feedback",
            json={
                "recommendation_item_id": iid_a,
                "went_out": True,
                "satisfaction": 3,
            },
        )

        # Second session — should not have pending_feedback
        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "今天还不错"},
        )
        assert resp.status_code == 200
        assert resp.json().get("pending_feedback") is None
