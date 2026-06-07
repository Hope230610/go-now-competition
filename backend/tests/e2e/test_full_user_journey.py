"""E2E test: full user journey from emotion input to memory summary.

Simulates a real user flowing through the entire product in a single test,
verifying that data persists correctly across all tables and the full
journey produces a coherent data trail.
"""

import asyncio

import pytest
from unittest.mock import patch, AsyncMock
from sqlalchemy import select, func

from app.models.emotion.emotion_session import EmotionSession
from app.models.emotion.emotion_analysis import EmotionAnalysis
from app.models.emotion.scenario import Scenario
from app.models.recommendation.recommendation import Recommendation
from app.models.recommendation.recommendation_item import RecommendationItem
from app.models.recommendation.recommendation_feedback import RecommendationFeedback
from app.models.recommendation.motivation_message import MotivationMessage
from app.models.behavior.behavior_policy_log import BehaviorPolicyLog
from app.models.behavior.behavior_event import UserBehaviorEvent
from app.models.behavior.action_session import ActionSession
from app.models.discovery.place import Place
from app.models.user.user_collection import UserCollection
from app.models.infra.interaction_log import InteractionLog

from tests.e2e.conftest import _make_gemini_mock


# Async no-op for orchestrator dispatch — prevents background tasks from
# interfering with the test session (event-loop mismatch on Windows).
async def _noop_dispatch(*args, **kwargs):
    pass


@pytest.mark.e2e
class TestFullUserJourney:

    @patch("app.services.orchestration.orchestrator.BehaviorRuntimeOrchestrator.dispatch_event_circulation", new=_noop_dispatch)
    @patch("app.services.orchestration.orchestrator.BehaviorRuntimeOrchestrator.dispatch_session_circulation", new=_noop_dispatch)
    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_complete_user_journey(
        self, mock_gemini_cls, e2e_client, e2e_db
    ):
        """Full user journey: analyze -> events -> behaviors -> feedback ->
        collections -> action lifecycle -> discovery feed -> memory summary."""

        mock_gemini_cls.return_value = _make_gemini_mock()

        # ── Step 1: Emotion Analysis ──────────────────────────────────

        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "我今天感觉很焦虑，不想待在家里"},
        )
        assert resp.status_code == 200
        data = resp.json()

        session_id = data["session_id"]
        assert session_id
        assert data["emotion_analysis"]["primary_emotion"]
        assert len(data["recommendations"]) >= 1
        assert data["motivation_message"]
        assert data["runtime_mode"] in ("normal", "fallback", "degraded", "crisis_lock")

        item_id = data["recommendations"][0]["recommendation_item_id"]

        # DB: EmotionSession
        result = await e2e_db.execute(
            select(EmotionSession).where(EmotionSession.public_id == session_id)
        )
        es = result.scalar_one_or_none()
        assert es is not None
        session_internal_id = es.id
        assert es.status.value == "completed"

        # DB: EmotionAnalysis
        result = await e2e_db.execute(
            select(EmotionAnalysis).where(EmotionAnalysis.session_id == session_internal_id)
        )
        assert result.scalar_one_or_none() is not None

        # DB: Scenario
        result = await e2e_db.execute(
            select(Scenario).where(Scenario.session_id == session_internal_id)
        )
        assert result.scalar_one_or_none() is not None

        # DB: Recommendation + items
        result = await e2e_db.execute(
            select(Recommendation).where(Recommendation.session_id == session_internal_id)
        )
        rec = result.scalar_one()
        rec_id = rec.id

        result = await e2e_db.execute(
            select(RecommendationItem).where(RecommendationItem.recommendation_id == rec_id)
        )
        items = result.scalars().all()
        assert len(items) >= 1

        # DB: MotivationMessage
        result = await e2e_db.execute(
            select(MotivationMessage).where(MotivationMessage.recommendation_id == rec_id)
        )
        assert result.scalar_one_or_none() is not None

        # DB: BehaviorPolicyLog
        result = await e2e_db.execute(
            select(BehaviorPolicyLog).where(BehaviorPolicyLog.session_id == session_internal_id)
        )
        bpl = result.scalar_one_or_none()
        assert bpl is not None
        assert bpl.policy
        assert 0.0 <= bpl.strength <= 1.0

        # ── Step 2: Event Ingestion ───────────────────────────────────

        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/events",
            json={"event_type": "recommendation_clicked"},
        )
        assert resp.status_code == 202
        assert resp.json()["acknowledged"] is True

        # DB: InteractionLog
        result = await e2e_db.execute(
            select(InteractionLog).where(
                InteractionLog.session_id == session_internal_id,
                InteractionLog.event_type == "recommendation_clicked",
            )
        )
        assert result.scalar_one_or_none() is not None

        # ── Step 3: Behavior Events ───────────────────────────────────

        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/behaviors",
            json={
                "event_type": "click_through",
                "device_id": "00000000-0000-0000-0000-000000000001",
            },
        )
        assert resp.status_code == 202

        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/behaviors",
            json={
                "event_type": "dwell",
                "device_id": "00000000-0000-0000-0000-000000000001",
                "event_data": {"dwell_seconds": 8.5},
            },
        )
        assert resp.status_code == 202

        # DB: UserBehaviorEvent
        result = await e2e_db.execute(
            select(func.count(UserBehaviorEvent.id)).where(
                UserBehaviorEvent.user_id == 1
            )
        )
        assert result.scalar() >= 2

        # ── Step 4: Seed a Place ──────────────────────────────────────

        place = Place(
            name="静安公园",
            city="上海",
            latitude=31.22,
            longitude=121.45,
            place_type="park",
            tags=["quiet", "nature"],
        )
        e2e_db.add(place)
        await e2e_db.commit()
        await e2e_db.refresh(place)
        place_public_id = str(place.public_id)

        # ── Step 5: Per-item Feedback ─────────────────────────────────

        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/recommendations/{item_id}/feedback",
            json={"feedback_action": "like"},
        )
        assert resp.status_code == 201
        fb_data = resp.json()
        assert fb_data["feedback_type"] == "explicit"
        assert fb_data["feedback_action"] == "like"
        assert fb_data["feedback_value"] == 1.0

        # DB: RecommendationFeedback
        result = await e2e_db.execute(
            select(RecommendationFeedback).where(
                RecommendationFeedback.session_id == session_internal_id
            )
        )
        fb = result.scalar_one()
        assert fb.feedback_action == "like"
        assert float(fb.feedback_value) == 1.0

        # ── Step 6: Session Feedback ──────────────────────────────────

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

        # DB: Recommendation updated (expire cached objects from step 1)
        e2e_db.expire_all()
        result = await e2e_db.execute(
            select(Recommendation).where(Recommendation.id == rec_id)
        )
        rec = result.scalar_one()
        assert rec.went_outcome is True
        assert rec.satisfaction == 4
        assert rec.mood_after == "better"

        # DB: BehaviorPolicyLog backfilled (expire stale cached version)
        e2e_db.expire_all()
        result = await e2e_db.execute(
            select(BehaviorPolicyLog).where(
                BehaviorPolicyLog.session_id == session_internal_id
            )
        )
        bpl = result.scalar_one()
        assert bpl.went_outcome is True
        assert bpl.satisfaction == 4

        # ── Step 7: Collections ───────────────────────────────────────

        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/collections",
            json={"place_id": place_public_id},
        )
        assert resp.status_code == 201
        coll = resp.json()
        assert coll["place_id"] == place_public_id
        assert coll["place_name"] == "静安公园"

        # DB: UserCollection
        result = await e2e_db.execute(
            select(UserCollection).where(UserCollection.user_id == 1)
        )
        uc = result.scalar_one()
        assert uc.soft_deleted_at is None

        # ── Step 8: Action Session Lifecycle ──────────────────────────

        # Create -> NAVIGATING
        resp = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/action",
            json={
                "emotion_session_id": session_id,
                "place_name": "静安公园",
                "latitude": 31.22,
                "longitude": 121.45,
            },
        )
        assert resp.status_code == 201
        action = resp.json()
        assert action["action_state"] == "NAVIGATING"
        assert action["navigation_opened_at"] is not None
        action_session_id = action["action_session_id"]

        # NAVIGATING -> DEPARTED
        resp = await e2e_client.patch(
            f"/api/v1/action/{action_session_id}",
            json={"action_state": "DEPARTED"},
        )
        assert resp.status_code == 200
        assert resp.json()["action_state"] == "DEPARTED"
        assert resp.json()["departure_confirmed_at"] is not None

        # DEPARTED -> ARRIVED
        resp = await e2e_client.patch(
            f"/api/v1/action/{action_session_id}",
            json={"action_state": "ARRIVED"},
        )
        assert resp.status_code == 200
        assert resp.json()["action_state"] == "ARRIVED"
        assert resp.json()["arrival_confirmed_at"] is not None

        # DB: ActionSession
        result = await e2e_db.execute(
            select(ActionSession).where(ActionSession.user_id == 1)
        )
        act = result.scalar_one()
        assert act.action_state == "ARRIVED"
        assert act.emotion_session_id == session_internal_id

        # ── Step 9: Discovery Feed ────────────────────────────────────

        resp = await e2e_client.get(
            "/api/v1/discovery/feed",
            params={"emotion": "anxiety", "intensity": 6},
        )
        assert resp.status_code == 200
        feed = resp.json()
        assert isinstance(feed["space_curation"], list)
        assert feed["contextual_suggestion"] is not None

        # ── Step 10: Memory Summary ───────────────────────────────────

        resp = await e2e_client.get("/api/v1/user/memory/summary")
        assert resp.status_code == 200
        memory = resp.json()
        assert memory["total_outings"] >= 1
        assert memory["last_outing"] is not None
        assert memory["last_outing"]["satisfaction"] == 4
        assert memory["last_outing"]["mood_after"] == "better"
        assert memory["trajectory_hint"] in ("improving", "stable", "struggling")
