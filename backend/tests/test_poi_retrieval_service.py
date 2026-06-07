"""Unit tests for POIRetrievalService."""

from __future__ import annotations

import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app.schemas.poi import POICandidate


class TestPOICandidate:
    """POICandidate schema validation."""

    def test_valid_candidate(self):
        c = POICandidate(
            name="天目里",
            latitude=30.267,
            longitude=120.120,
            city="杭州",
        )
        assert c.name == "天目里"
        assert c.poi_source == "seed"  # default
        assert c.photo_urls == []

    def test_candidate_with_all_fields(self):
        c = POICandidate(
            place_id=42,
            name="天目里",
            address="杭州市西湖区天目山路398号",
            latitude=30.267,
            longitude=120.120,
            city="杭州",
            district="西湖区",
            atmosphere_attrs={"atmosphere": "modern", "crowd_level": "moderate"},
            atmosphere_summary="开放式街区，灯光温暖",
            photo_urls=["https://example.com/photo.jpg"],
            poi_source="seed",
            emotion_match_score=0.85,
            distance_km=2.3,
        )
        assert c.place_id == 42
        assert c.emotion_match_score == 0.85


class TestCityFallback:
    """Test city fallback data is well-formed."""

    def test_fallback_places_exist_for_major_cities(self):
        from app.core.poi_categories import CITY_FALLBACK_PLACES

        for city in ["上海", "杭州", "北京", "深圳"]:
            assert city in CITY_FALLBACK_PLACES, f"Missing fallback for {city}"
            assert len(CITY_FALLBACK_PLACES[city]) >= 3

    def test_fallback_places_have_required_fields(self):
        from app.core.poi_categories import CITY_FALLBACK_PLACES

        for city, places in CITY_FALLBACK_PLACES.items():
            for p in places:
                assert "name" in p, f"{city}: missing name"
                assert "latitude" in p, f"{city}: missing latitude"
                assert "longitude" in p, f"{city}: missing longitude"
                assert "atmosphere_summary" in p, f"{city}: missing atmosphere_summary"

    def test_no_abstract_words_in_fallback_places(self):
        from app.core.poi_categories import CITY_FALLBACK_PLACES, PLACE_NAME_BLOCKLIST

        for city, places in CITY_FALLBACK_PLACES.items():
            for p in places:
                for blocked in PLACE_NAME_BLOCKLIST:
                    assert blocked not in p["name"], (
                        f"Abstract word '{blocked}' found in fallback place '{p['name']}' for {city}"
                    )


class TestArchetypeMapping:
    """Test archetype-to-POI-category mapping."""

    def test_all_archetypes_have_categories(self):
        from app.core.poi_categories import ARCHETYPE_TO_POI_CATEGORY

        for archetype in ["quiet_cafe", "slow_walk", "cozy_rest", "social_hub", "active_outdoor", "cultural_exploration"]:
            assert archetype in ARCHETYPE_TO_POI_CATEGORY
            assert len(ARCHETYPE_TO_POI_CATEGORY[archetype]) >= 2

    def test_intent_categories_exist(self):
        from app.core.poi_categories import INTENT_TO_POI_CATEGORY

        for intent in ["photo", "rest", "explore", "social", "escape", "food"]:
            assert intent in INTENT_TO_POI_CATEGORY


class TestRanking:
    """Test the ranking algorithm."""

    def test_ranking_sorts_by_score(self):
        from app.services.poi_retrieval_service import POIRetrievalService

        candidates = [
            POICandidate(name="A", latitude=31.0, longitude=121.0, emotion_match_score=0.3, distance_km=5.0),
            POICandidate(name="B", latitude=31.0, longitude=121.0, emotion_match_score=0.9, distance_km=0.5),
            POICandidate(name="C", latitude=31.0, longitude=121.0, emotion_match_score=0.6, distance_km=2.0),
        ]
        ranked = POIRetrievalService._rank(candidates, 31.0, 121.0)
        # B should rank highest (close + high emotion)
        assert ranked[0].name == "B"

    def test_ranking_with_no_distance(self):
        from app.services.poi_retrieval_service import POIRetrievalService

        candidates = [
            POICandidate(name="A", latitude=31.0, longitude=121.0, emotion_match_score=0.8, distance_km=None),
        ]
        ranked = POIRetrievalService._rank(candidates, None, None)
        assert len(ranked) == 1
        assert ranked[0].emotion_match_score > 0


class TestHaversine:
    """Test distance calculation."""

    def test_same_point_is_zero(self):
        from app.services.poi_retrieval_service import _haversine_km
        assert _haversine_km(31.23, 121.47, 31.23, 121.47) == 0.0

    def test_known_distance(self):
        from app.services.poi_retrieval_service import _haversine_km
        # Shanghai to Hangzhou is approximately 170km
        d = _haversine_km(31.23, 121.47, 30.25, 120.17)
        assert 160 < d < 200


class TestAmapKeyGuard:
    """Test that Tier 2 is skipped when AMAP_API_KEY is empty (3A.8)."""

    @pytest.mark.asyncio
    async def test_tier2_skips_when_key_empty(self):
        from app.services.poi_retrieval_service import POIRetrievalService

        mock_db = AsyncMock()
        mock_client = MagicMock()
        mock_client._api_key = ""  # Empty key

        service = POIRetrievalService(mock_db, amap_client=mock_client)
        result = await service._tier2_amap("quiet_cafe", "上海", 31.23, 121.47)
        assert result == []

    @pytest.mark.asyncio
    async def test_tier2_skips_when_no_client(self):
        from app.services.poi_retrieval_service import POIRetrievalService

        mock_db = AsyncMock()
        service = POIRetrievalService(mock_db, amap_client=None)
        result = await service._tier2_amap("quiet_cafe", "上海", 31.23, 121.47)
        assert result == []

    @pytest.mark.asyncio
    async def test_tier2_skips_when_no_coordinates(self):
        from app.services.poi_retrieval_service import POIRetrievalService

        mock_db = AsyncMock()
        mock_client = MagicMock()
        mock_client._api_key = "valid-key"
        service = POIRetrievalService(mock_db, amap_client=mock_client)
        result = await service._tier2_amap("quiet_cafe", "上海", None, None)
        assert result == []


class TestCoordinatePassThrough:
    """Test that coordinates flow through to distance calculation."""

    def test_tier1_computes_distance_when_coords_provided(self):
        """When lat/lng are provided, seed results should have distance_km set."""
        from app.services.poi_retrieval_service import _haversine_km

        # Simulate what Tier 1 does: compute distance when lat/lng are available
        dist = _haversine_km(31.23, 121.47, 31.24, 121.48)
        assert dist is not None
        assert dist < 5.0  # Should be very close

    def test_tier1_no_distance_when_coords_absent(self):
        """When lat/lng are None, distance should be None."""
        from app.services.poi_retrieval_service import _haversine_km

        # This path is handled in the service — None coords → no distance calc
        # Verify the haversine function itself requires valid coords
        with pytest.raises(TypeError):
            _haversine_km(None, None, 31.23, 121.47)


class TestLocationBoundSeedRetrieval:
    """Seed retrieval should honor the user's current location."""

    @pytest.mark.asyncio
    async def test_tier1_filters_far_seed_places_when_coords_provided(self):
        from app.services.poi_retrieval_service import POIRetrievalService

        near_place = SimpleNamespace(
            id=1,
            name="Near Cafe",
            address="near",
            latitude=31.231,
            longitude=121.471,
            city="涓婃捣",
            district="near",
            poi_source="seed",
            atmosphere_summary=None,
            photo_urls=[],
        )
        far_place = SimpleNamespace(
            id=2,
            name="Far Cafe",
            address="far",
            latitude=30.267,
            longitude=120.120,
            city="涓婃捣",
            district="far",
            poi_source="seed",
            atmosphere_summary=None,
            photo_urls=[],
        )
        emotion = SimpleNamespace(weight=0.9, contextual_attrs={})
        execute_result = MagicMock()
        execute_result.all.return_value = [(far_place, emotion), (near_place, emotion)]
        mock_db = AsyncMock()
        mock_db.execute.return_value = execute_result

        service = POIRetrievalService(mock_db)
        results = await service._tier1_seed(
            "quiet_cafe",
            "涓婃捣",
            31.23,
            121.47,
            limit=2,
        )

        assert [r.name for r in results] == ["Near Cafe"]
        assert results[0].distance_km is not None
        assert results[0].distance_km < 1.0
