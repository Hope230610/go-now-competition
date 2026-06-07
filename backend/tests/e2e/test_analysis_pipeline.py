"""E2E tests for the analysis pipeline: POST /api/v1/sessions/analyze."""

import pytest
from unittest.mock import patch, AsyncMock
from sqlalchemy import select

from app.models.emotion.emotion_session import EmotionSession
from app.models.emotion.emotion_analysis import EmotionAnalysis
from app.models.emotion.scenario import Scenario
from app.models.recommendation.recommendation import Recommendation
from app.models.recommendation.recommendation_item import RecommendationItem
from app.models.recommendation.motivation_message import MotivationMessage
from app.models.behavior.behavior_policy_log import BehaviorPolicyLog

from tests.e2e.conftest import (
    _make_gemini_mock,
    MOCK_EMOTION,
    MOCK_RECOMMENDATION,
    MOCK_MOTIVATION,
)


@pytest.mark.e2e
class TestAnalysisPipelineNormal:

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_analyze_returns_complete_response(self, mock_gemini_cls, e2e_client):
        """T2.1: Normal analyze request returns full AnalyzeResponse structure."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "我今天感觉很焦虑，不想待在家里"},
        )
        assert resp.status_code == 200
        data = resp.json()

        # Top-level fields
        assert data["session_id"]
        assert isinstance(data["session_id"], str)
        assert "emotion_analysis" in data
        assert "scenario_reasoning" in data
        assert "recommendations" in data
        assert "motivation_message" in data
        assert data["runtime_mode"] in ("normal", "fallback", "degraded")

        # Emotion analysis
        ea = data["emotion_analysis"]
        assert ea["primary_emotion"]
        assert 1 <= ea["intensity"] <= 10
        assert 0.0 <= ea["confidence"] <= 1.0

        # Scenario reasoning
        sr = data["scenario_reasoning"]
        assert sr["scenario_type"]
        assert sr["strategy"]

        # Recommendations
        recs = data["recommendations"]
        assert len(recs) >= 1

        # Motivation
        assert data["motivation_message"]
        assert isinstance(data["motivation_message"], str)

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_analyze_persists_all_models(self, mock_gemini_cls, e2e_client, e2e_db):
        """T2.2: Analysis results are persisted to all relevant DB tables."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "今天心情不太好，有点孤独"},
        )
        assert resp.status_code == 200
        session_id = resp.json()["session_id"]

        # EmotionSession
        result = await e2e_db.execute(
            select(EmotionSession).where(EmotionSession.public_id == session_id)
        )
        es = result.scalar_one_or_none()
        assert es is not None
        assert es.status.value == "completed"

        # EmotionAnalysis
        result = await e2e_db.execute(
            select(EmotionAnalysis).where(EmotionAnalysis.session_id == es.id)
        )
        ea = result.scalar_one_or_none()
        assert ea is not None
        assert ea.primary_emotion

        # Scenario
        result = await e2e_db.execute(
            select(Scenario).where(Scenario.session_id == es.id)
        )
        sc = result.scalar_one_or_none()
        assert sc is not None
        assert sc.scenario_type

        # Recommendation
        result = await e2e_db.execute(
            select(Recommendation).where(Recommendation.session_id == es.id)
        )
        rec = result.scalar_one_or_none()
        assert rec is not None
        assert rec.strategy_used

        # RecommendationItem
        result = await e2e_db.execute(
            select(RecommendationItem).where(RecommendationItem.recommendation_id == rec.id)
        )
        items = result.scalars().all()
        assert len(items) >= 1

        # MotivationMessage
        result = await e2e_db.execute(
            select(MotivationMessage).where(MotivationMessage.recommendation_id == rec.id)
        )
        mm = result.scalar_one_or_none()
        assert mm is not None
        assert mm.message_text

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_recommendation_items_have_scoring_fields(self, mock_gemini_cls, e2e_client):
        """T2.3: Each RecommendationItemResponse contains scoring and metadata fields."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "感觉有点累"},
        )
        assert resp.status_code == 200
        recs = resp.json()["recommendations"]

        for rec in recs:
            assert "recommendation_item_id" in rec
            assert "title" in rec
            assert "description" in rec
            assert "reason" in rec
            assert "location_name" in rec
            assert "activity_type" in rec
            assert "estimated_time" in rec
            assert "emotion_match_score" in rec
            assert "scenario_fit_score" in rec
            assert 0.0 <= rec["emotion_match_score"] <= 1.0
            assert 0.0 <= rec["scenario_fit_score"] <= 1.0


@pytest.mark.e2e
class TestAnalysisPipelineExperiment:

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_experiment_context_propagated(self, mock_gemini_cls, e2e_client, e2e_db):
        """T7.3: Request with X-Experiment-Id header records experiment context."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "今天想出去走走"},
            headers={"X-Experiment-Id": "test_exp_001"},
        )
        assert resp.status_code == 200
        session_id = resp.json()["session_id"]

        # Check EmotionSession has experiment_context
        result = await e2e_db.execute(
            select(EmotionSession).where(EmotionSession.public_id == session_id)
        )
        es = result.scalar_one_or_none()
        assert es is not None
        assert es.experiment_context is not None

        # Check BehaviorPolicyLog has experiment_id
        result = await e2e_db.execute(
            select(BehaviorPolicyLog).where(BehaviorPolicyLog.session_id == es.id)
        )
        log = result.scalar_one_or_none()
        assert log is not None
        assert log.experiment_id is not None
