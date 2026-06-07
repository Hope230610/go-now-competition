"""E2E tests for concurrent request scenarios."""

import asyncio
import pytest
from unittest.mock import patch

from tests.e2e.conftest import _make_gemini_mock


@pytest.mark.e2e
class TestConcurrent:

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_concurrent_analyze_requests(self, mock_gemini_cls, e2e_client):
        """T8.1: Multiple concurrent analyze requests all succeed with unique session IDs."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        async def analyze_request():
            return await e2e_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "并发测试请求"},
            )

        # Send 3 concurrent requests
        responses = await asyncio.gather(
            analyze_request(),
            analyze_request(),
            analyze_request(),
        )

        session_ids = set()
        for resp in responses:
            assert resp.status_code == 200
            data = resp.json()
            assert data["session_id"]
            session_ids.add(data["session_id"])

        # All session IDs should be unique
        assert len(session_ids) == 3

    @patch("app.services.pipeline_adapter.GeminiClient")
    async def test_concurrent_feedback_and_analyze(self, mock_gemini_cls, e2e_client):
        """T8.2: Submitting feedback and new analyze concurrently — no deadlock."""
        mock_gemini_cls.return_value = _make_gemini_mock()

        # Create a session first
        resp = await e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "准备并发测试"},
        )
        assert resp.status_code == 200
        session_id = resp.json()["session_id"]
        item_id = resp.json()["recommendations"][0]["recommendation_item_id"]

        # Now concurrently: submit feedback + new analyze
        feedback_task = e2e_client.post(
            f"/api/v1/sessions/{session_id}/feedback",
            json={
                "recommendation_item_id": item_id,
                "went_out": True,
                "satisfaction": 4,
            },
        )
        analyze_task = e2e_client.post(
            "/api/v1/sessions/analyze",
            json={"text": "并发分析请求"},
        )

        feedback_resp, analyze_resp = await asyncio.gather(feedback_task, analyze_task)

        # Both should succeed without deadlock
        assert feedback_resp.status_code == 201
        assert analyze_resp.status_code == 200
        assert analyze_resp.json()["session_id"]
