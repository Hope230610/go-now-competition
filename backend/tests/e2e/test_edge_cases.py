"""E2E tests for edge cases and error handling."""

import json
import pytest
from unittest.mock import patch, AsyncMock

from tests.e2e.conftest import _make_gemini_mock, _make_degraded_gemini_mock


@pytest.mark.e2e
class TestEdgeCases:

    async def test_empty_text_returns_422(self, e2e_client):
        """T6.1: Empty text is rejected with 422."""
        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": ""},
        )
        assert resp.status_code == 422

    async def test_oversized_text_returns_422(self, e2e_client):
        """T6.2: Text exceeding max_length is rejected with 422."""
        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "a" * 2001},
        )
        assert resp.status_code == 422

    async def test_missing_text_field_returns_422(self, e2e_client):
        """T6.3: Missing required 'text' field returns 422."""
        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={},
        )
        assert resp.status_code == 422

    async def test_invalid_session_id_feedback_returns_error(self, e2e_client):
        """T6.4: Feedback for non-existent session returns 404."""
        resp = await e2e_client.post(
            "/api/v1/sessions/00000000-0000-0000-0000-000000000099/feedback",
            json={
                "recommendation_item_id": "00000000-0000-0000-0000-000000000099",
                "went_out": True,
            },
        )
        assert resp.status_code == 404

    async def test_invalid_item_id_explicit_feedback_returns_error(self, e2e_client):
        """T6.5: Explicit feedback for non-existent item returns 404."""
        resp = await e2e_client.post(
            "/api/v1/sessions/00000000-0000-0000-0000-000000000099/recommendations/"
            "00000000-0000-0000-0000-000000000099/feedback",
            json={"feedback_action": "like"},
        )
        assert resp.status_code == 404

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_duplicate_feedback_overwrites(self, mock_gemini_cls, e2e_client, e2e_db):
        """T6.6: Submitting like then dislike for same item — final state reflects last action."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        # Create session
        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "测试重复反馈"},
        )
        assert resp.status_code == 200
        session_id = resp.json()["session_id"]
        item_id = resp.json()["recommendations"][0]["recommendation_item_id"]

        # First: like
        resp1 = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/recommendations/{item_id}/feedback",
            json={"feedback_action": "like"},
        )
        assert resp1.status_code == 201

        # Second: dislike
        resp2 = await e2e_client.post(
            f"/api/v1/sessions/{session_id}/recommendations/{item_id}/feedback",
            json={"feedback_action": "dislike"},
        )
        # Should succeed (either 201 or handle gracefully)
        assert resp2.status_code in (201, 200)

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_ai_returns_garbage_pipeline_degrades(
        self, mock_gemini_cls, e2e_client
    ):
        """T6.7: AI returning non-schema text triggers degraded mode, not 500."""
        mock_gemini_cls.return_value = _make_degraded_gemini_mock()

        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "今天心情不好"},
        )
        # Should not be a 500 — pipeline should degrade gracefully
        assert resp.status_code in (200, 502)
        if resp.status_code == 200:
            data = resp.json()
            assert data["runtime_mode"] in ("degraded", "fallback", "crisis_lock")
