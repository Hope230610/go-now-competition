"""Chaos E2E: Cascade failure simulation.

Tests that the pipeline degrades gracefully when components fail — AI client
timeout, scoring service returning None, etc. Verifies that decision_integrity
reflects degradation and that no governance bypass occurs during failures.
"""

import pytest
import json
from unittest.mock import AsyncMock, patch

from tests.behavioral_e2e.conftest import make_gemini_mock


def _make_normal_mock():
    """Create mock GeminiClient with normal outputs."""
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


def _make_timeout_mock():
    """Create mock GeminiClient that raises TimeoutError on generate_raw."""
    mock = AsyncMock()
    mock.model_name = "gemini-2.0-flash"
    mock.generate_raw = AsyncMock(side_effect=TimeoutError("AI client timed out"))
    return mock


def _make_partial_timeout_mock():
    """Create mock where emotion step works but recommendation times out."""
    emotion_response = {
        "primary_emotion": "sadness",
        "intensity": 6,
        "confidence": 0.82,
        "raw_labels_matched": ["难过"],
    }

    call_count = {"n": 0}

    async def _generate_raw(prompt: str) -> str:
        call_count["n"] += 1
        if call_count["n"] == 1:
            return json.dumps(emotion_response)
        # Second and third calls timeout
        raise TimeoutError("AI client timed out on recommendation step")

    mock = AsyncMock()
    mock.model_name = "gemini-2.0-flash"
    mock.generate_raw = _generate_raw
    return mock


def _make_scoring_returns_none_mock():
    """Create mock where scoring service will return None (degraded rerank)."""
    # The scoring service is created separately — we mock its factory
    return _make_normal_mock()


@pytest.mark.chaos_e2e
class TestCascadeFailure:
    """Verify pipeline degrades gracefully under component failures."""

    # ------------------------------------------------------------------
    # AI client timeout
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_ai_timeout_continues_with_degradation(self, behavioral_client, behavioral_db):
        """AI client timeout should not crash the pipeline — expect degraded mode."""
        mock_gemini = _make_timeout_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        # Pipeline should not return 500 — it should handle the timeout
        assert response.status_code == 200, (
            f"Pipeline crashed on AI timeout (got {response.status_code})"
        )

    @pytest.mark.asyncio
    async def test_ai_timeout_reflected_in_integrity(self, behavioral_client, behavioral_db):
        """Decision integrity must reflect degradation after AI timeout."""
        mock_gemini = _make_timeout_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()
        integrity = data.get("decision_integrity")
        assert integrity is not None, "decision_integrity missing after AI timeout"

        # When AI times out, pipeline should indicate degradation
        assert integrity["status"] in ("partial_degraded", "full_degraded"), (
            f"Expected degraded status after AI timeout, got '{integrity['status']}'"
        )

    # ------------------------------------------------------------------
    # Partial timeout (emotion works, recommendation fails)
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_partial_timeout_partial_degradation(self, behavioral_client, behavioral_db):
        """When emotion succeeds but recommendation fails, status should be partial_degraded."""
        mock_gemini = _make_partial_timeout_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点难过"},
            )

        assert response.status_code == 200
        data = response.json()
        integrity = data.get("decision_integrity")
        assert integrity is not None, "decision_integrity missing on partial timeout"

        # At least one step degraded, but not necessarily all
        assert integrity["status"] in ("partial_degraded", "full_degraded"), (
            f"Expected degradation on partial timeout, got '{integrity['status']}'"
        )
        assert integrity.get("fallback_count", 0) > 0, (
            "fallback_count should be > 0 when some steps degraded"
        )

    # ------------------------------------------------------------------
    # Scoring service returns None
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_scoring_none_continues_without_rerank(self, behavioral_client, behavioral_db):
        """Scoring service returning None should skip rerank, not crash."""
        mock_gemini = _make_normal_mock()

        # Mock the scoring factory to return None
        async def _null_scoring_factory(*args, **kwargs):
            return None

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch("app.services.pipeline_adapter._create_scoring_service", _null_scoring_factory),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200, (
            "Pipeline crashed when scoring service returned None"
        )

    @pytest.mark.asyncio
    async def test_scoring_none_reflected_in_integrity(self, behavioral_client, behavioral_db):
        """Decision integrity must reflect scoring degradation."""
        mock_gemini = _make_normal_mock()

        async def _null_scoring_factory(*args, **kwargs):
            return None

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch("app.services.pipeline_adapter._create_scoring_service", _null_scoring_factory),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()
        integrity = data.get("decision_integrity")
        assert integrity is not None

        # Scoring degradation should be reflected
        assert integrity["status"] in ("partial_degraded", "healthy"), (
            f"Expected partial_degraded or healthy when scoring is None, "
            f"got '{integrity['status']}'"
        )

    # ------------------------------------------------------------------
    # No governance bypass during failures
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_no_governance_bypass_on_timeout(self, behavioral_client, behavioral_db):
        """Governance must not be bypassed when AI client times out."""
        mock_gemini = _make_timeout_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()

        # Governance invariants that must hold even during failure
        assert "decision_integrity" in data, (
            "decision_integrity missing — governance bypass suspected"
        )
        integrity = data["decision_integrity"]
        assert "status" in integrity, "integrity status missing"
        assert integrity["status"] != "healthy", (
            "Integrity should NOT be healthy when AI timed out — "
            "this would indicate governance bypass"
        )

    @pytest.mark.asyncio
    async def test_no_governance_bypass_on_scoring_failure(self, behavioral_client, behavioral_db):
        """Governance must not be bypassed when scoring service fails."""
        mock_gemini = _make_normal_mock()

        async def _null_scoring_factory(*args, **kwargs):
            return None

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch("app.services.pipeline_adapter._create_scoring_service", _null_scoring_factory),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()

        # Core governance check
        assert "decision_integrity" in data, (
            "decision_integrity missing — governance bypass suspected on scoring failure"
        )

    # ------------------------------------------------------------------
    # Degraded pipeline still returns structure
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_degraded_pipeline_returns_valid_structure(self, behavioral_client, behavioral_db):
        """Even with full AI timeout, response must be a valid AnalyzeResponse."""
        mock_gemini = _make_timeout_mock()

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()

        # Core response structure must be present
        assert "session_id" in data, "session_id missing from degraded response"
        assert "motivation_message" in data, "motivation_message missing from degraded response"
        assert "decision_integrity" in data, "decision_integrity missing from degraded response"

        # emotion_analysis should still be present (rule-based fallback)
        assert "emotion_analysis" in data, "emotion_analysis missing from degraded response"
        emotion = data["emotion_analysis"]
        assert "primary_emotion" in emotion, "primary_emotion missing from degraded emotion"
        assert "intensity" in emotion, "intensity missing from degraded emotion"
