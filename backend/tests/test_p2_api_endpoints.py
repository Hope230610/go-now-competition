"""Tests for P2 API endpoints."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from httpx import AsyncClient

from app.middleware.identity import IdentityMiddleware


# ---------------------------------------------------------------------------
# Identity middleware bypass (shared across tests that hit /api/v1/*)
# ---------------------------------------------------------------------------

async def _mock_identity_dispatch(self, request, call_next):
    """Bypass identity resolution: inject dummy state directly."""
    request.state.user_id = 1
    request.state.device_id = "00000000-0000-0000-0000-000000000001"
    request.state.identity = MagicMock()
    request.state.runtime_session = None
    return await call_next(request)


@pytest.fixture(autouse=True)
def _auto_identity_bypass():
    """Automatically bypass IdentityMiddleware for all tests in this file."""
    with patch.object(IdentityMiddleware, "dispatch", _mock_identity_dispatch):
        yield


# ---------------------------------------------------------------------------
# Behavior events endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_behavior_event_valid_type(client_with_db):
    """POST /sessions/{id}/behaviors with valid event type."""
    with patch(
        "app.api.v1.behaviors.EmotionSessionRepository"
    ) as MockSessionRepo, patch(
        "app.api.v1.behaviors.BehaviorEventService"
    ) as MockService:
        mock_session = MagicMock()
        mock_session.user_id = 1
        mock_session.id = 10
        MockSessionRepo.return_value.get_by_public_id = AsyncMock(
            return_value=mock_session
        )
        MockService.return_value.record_event = AsyncMock(
            return_value={"event_id": 1, "acknowledged": True}
        )

        resp = await client_with_db.post(
            "/api/v1/sessions/test-session/behaviors",
            json={"event_type": "visit", "place_id": 42},
        )

    assert resp.status_code == 202
    assert resp.json()["acknowledged"] is True


@pytest.mark.asyncio
async def test_behavior_event_invalid_type(client_with_db):
    """POST /sessions/{id}/behaviors with invalid event type."""
    with patch(
        "app.api.v1.behaviors.EmotionSessionRepository"
    ) as MockSessionRepo:
        mock_session = MagicMock()
        mock_session.user_id = 1
        MockSessionRepo.return_value.get_by_public_id = AsyncMock(
            return_value=mock_session
        )

        resp = await client_with_db.post(
            "/api/v1/sessions/test-session/behaviors",
            json={"event_type": "invalid_action"},
        )

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_behavior_event_session_not_found(client_with_db):
    """POST /sessions/{id}/behaviors with non-existent session."""
    with patch(
        "app.api.v1.behaviors.EmotionSessionRepository"
    ) as MockSessionRepo:
        MockSessionRepo.return_value.get_by_public_id = AsyncMock(
            return_value=None
        )

        resp = await client_with_db.post(
            "/api/v1/sessions/nonexistent/behaviors",
            json={"event_type": "visit"},
        )

    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Place tags endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_place_tags_update(client_with_db):
    """PATCH /places/{id}/tags with valid attributes."""
    with patch(
        "app.api.v1.place_tags.PlaceRepository"
    ) as MockPlaceRepo, patch(
        "app.api.v1.place_tags.PlaceTagService"
    ) as MockService:
        MockPlaceRepo.return_value.find_by_id = AsyncMock(
            return_value=MagicMock()
        )
        MockService.return_value.update_tags = AsyncMock(
            return_value={"atmosphere": "quiet", "setting": "indoor"}
        )

        resp = await client_with_db.patch(
            "/api/v1/places/42/tags",
            json={
                "contextual_attrs": {
                    "atmosphere": "quiet",
                    "setting": "indoor",
                }
            },
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["place_id"] == 42


@pytest.mark.asyncio
async def test_place_tags_place_not_found(client_with_db):
    """PATCH /places/{id}/tags with non-existent place."""
    with patch(
        "app.api.v1.place_tags.PlaceRepository"
    ) as MockPlaceRepo:
        MockPlaceRepo.return_value.find_by_id = AsyncMock(return_value=None)

        resp = await client_with_db.patch(
            "/api/v1/places/999/tags",
            json={
                "contextual_attrs": {"atmosphere": "quiet"}
            },
        )

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_place_tags_invalid_atmosphere(client_with_db):
    """PATCH /places/{id}/tags with invalid atmosphere value."""
    resp = await client_with_db.patch(
        "/api/v1/places/42/tags",
        json={
            "contextual_attrs": {"atmosphere": "chaotic"}
        },
    )

    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Feedback stats endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_feedback_stats_empty(client_with_db):
    """GET /users/{id}/feedback/stats with no data."""
    with patch(
        "app.api.v1.recommendation_feedback.RecommendationFeedbackService"
    ) as MockService:
        MockService.return_value.get_feedback_stats = AsyncMock(
            return_value={
                "total_feedbacks": 0,
                "success_rate": 0.0,
                "place_type_success": {},
                "data_points_by_type": {},
            }
        )

        resp = await client_with_db.get(
            "/api/v1/users/1/feedback/stats",
        )

    assert resp.status_code == 200
    assert resp.json()["total_feedbacks"] == 0
