"""Tests for location-grounded discovery feed cards."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.discovery.feed_aggregator import get_discovery_feed
from app.services.nearby_search import NearbyPlaceResult


def _nearby_result() -> NearbyPlaceResult:
    place = SimpleNamespace(
        id=1,
        public_id="place-001",
        name="静心咖啡",
        address="上海市浦东新区",
        latitude=31.23,
        longitude=121.47,
        place_type="cafe",
        avg_stay_minutes=40,
        city_id=1,
        tags=["安静", "舒适"],
    )
    return NearbyPlaceResult(
        place=place,
        distance_km=0.5,
        emotion_match_score=0.8,
        ranking_score=0.85,
        primary_emotion="疲惫",
        emotion_reason="安静的环境适合放松",
    )


@pytest.mark.asyncio
async def test_feed_uses_current_location_for_place_backed_cards():
    db = AsyncMock()
    service = MagicMock()
    service.search = AsyncMock(return_value=[_nearby_result()])

    state_repo = MagicMock()
    state_repo.get_by_user_id = AsyncMock(return_value=None)

    with patch(
        "app.services.discovery.feed_aggregator.NearbySearchService",
        return_value=service,
    ), patch(
        "app.services.discovery.feed_aggregator.BehaviorStateRepository",
        return_value=state_repo,
    ), patch(
        "app.services.discovery.feed_aggregator.get_memory_summary",
        AsyncMock(return_value=None),
    ):
        feed = await get_discovery_feed(
            db,
            user_id=1,
            emotion="fatigue",
            intensity=6,
            lat=31.23,
            lng=121.47,
            limit=20,
        )

    service.search.assert_awaited_once()
    assert service.search.await_args.kwargs["lat"] == 31.23
    assert service.search.await_args.kwargs["lng"] == 121.47
    assert service.search.await_args.kwargs["emotion_filter"] == "疲惫"

    assert feed.space_curation[0].title == "静心咖啡"
    assert feed.space_curation[0].place_id == 1
    assert feed.space_curation[0].coordinates == {"lat": 31.23, "lng": 121.47}
    assert feed.nearby_places[0].id == 1
    assert feed.nearby_places[0].public_id == "place-001"
