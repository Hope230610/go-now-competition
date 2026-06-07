"""Tests for AmapRouteClient — caching, fallback, transport mode selection."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.amap_route_client import AmapRouteClient, RouteResult


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def client():
    return AmapRouteClient(api_key="test-key")


@pytest.fixture
def mock_amap_response():
    """Successful Amap walking response payload."""
    return {
        "status": "1",
        "route": {
            "paths": [
                {
                    "distance": "1200",
                    "duration": "900",
                }
            ]
        },
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

async def test_route_result_fields(mock_amap_response):
    """RouteResult returned from a successful fetch has correct fields."""
    with patch.object(AmapRouteClient, "_fetch_route", new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = RouteResult(
            distance_m=1200, duration_s=900, estimated=False, mode="walking",
        )
        client = AmapRouteClient(api_key="test-key")
        result = await client.get_route(116.39, 39.90, 116.40, 39.91, "walking")

    assert result.distance_m == 1200
    assert result.duration_s == 900
    assert result.estimated is False
    assert result.mode == "walking"


async def test_cache_hit(mock_amap_response):
    """Second call with identical params should return the cached result without calling the API."""
    with patch.object(AmapRouteClient, "_fetch_route", new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = RouteResult(
            distance_m=1200, duration_s=900, estimated=False, mode="walking",
        )
        client = AmapRouteClient(api_key="test-key")

        first = await client.get_route(116.39, 39.90, 116.40, 39.91, "walking")
        second = await client.get_route(116.39, 39.90, 116.40, 39.91, "walking")

    assert first is second
    assert mock_fetch.call_count == 1, "API should only be called once (cache hit on second)"


async def test_haversine_fallback_on_error():
    """When _fetch_route raises, the client should fall back to Haversine with estimated=True."""
    with patch.object(AmapRouteClient, "_fetch_route", new_callable=AsyncMock) as mock_fetch:
        mock_fetch.side_effect = ConnectionError("network down")

        client = AmapRouteClient(api_key="test-key")
        result = await client.get_route(116.39, 39.90, 116.40, 39.91, "walking")

    assert result.estimated is True
    assert result.distance_m > 0
    assert result.duration_s > 0


def test_select_transport_mode():
    """select_transport_mode: <=5km -> walking, >5km -> driving."""
    assert AmapRouteClient.select_transport_mode(1000) == "walking"
    assert AmapRouteClient.select_transport_mode(3000) == "walking"
    assert AmapRouteClient.select_transport_mode(5000) == "walking"
    assert AmapRouteClient.select_transport_mode(5001) == "driving"
    assert AmapRouteClient.select_transport_mode(20000) == "driving"
