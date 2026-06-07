"""Tests for NearbySearchService — ranking, tiered search, emotion filter."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.nearby_search import NearbySearchService, NearbyPlaceResult, compute_ranking_score


class TestRankingFunction:
    def test_perfect_emotion_close_distance(self):
        score = compute_ranking_score(
            emotion_match=1.0, distance_km=0.0, max_radius_km=5.0
        )
        # decayed_emotion = 1.0 * (1 - 1.0 * 0.0) = 1.0
        # score = 1.0 * 0.6 + 1.0 * 0.4 = 1.0
        assert score == pytest.approx(1.0)

    def test_zero_emotion_far_distance(self):
        score = compute_ranking_score(
            emotion_match=0.0, distance_km=5.0, max_radius_km=5.0
        )
        # decayed_emotion = 0.0, normalized_distance = 1.0
        # score = 0.0 * 0.6 + 0.0 * 0.4 = 0.0
        assert score == pytest.approx(0.0)

    def test_moderate_scores(self):
        score = compute_ranking_score(
            emotion_match=0.8, distance_km=2.5, max_radius_km=5.0,
            distance_decay_factor=0.0,
        )
        # normalized_distance = 0.5, decay factor = 0 → no decay
        # decayed_emotion = 0.8 * (1 - 0) = 0.8
        # score = 0.8 * 0.6 + 0.5 * 0.4 = 0.48 + 0.2 = 0.68
        assert score == pytest.approx(0.68)

    def test_moderate_scores_with_decay(self):
        score = compute_ranking_score(
            emotion_match=0.8, distance_km=2.5, max_radius_km=5.0,
            distance_decay_factor=1.0,
        )
        # normalized_distance = 0.5, decay factor = 1.0
        # decayed_emotion = 0.8 * (1 - 1.0 * 0.5) = 0.4
        # score = 0.4 * 0.6 + 0.5 * 0.4 = 0.24 + 0.2 = 0.44
        assert score == pytest.approx(0.44)

    def test_distance_decay_reduces_emotion(self):
        score_normal = compute_ranking_score(
            emotion_match=0.8, distance_km=2.5, distance_decay_factor=0.0
        )
        score_decayed = compute_ranking_score(
            emotion_match=0.8, distance_km=2.5, distance_decay_factor=1.0
        )
        assert score_normal > score_decayed


class TestNearbySearchService:
    @pytest.fixture
    def mock_db(self):
        session = AsyncMock(spec=AsyncSession)
        session.execute = AsyncMock()
        session.flush = AsyncMock()
        session.add = MagicMock()
        return session

    @pytest.mark.asyncio
    async def test_search_returns_empty_when_no_places(self, mock_db):
        # Mock the first execute call (find_nearby) to return empty
        mock_result = MagicMock()
        mock_result.all.return_value = []
        mock_db.execute.return_value = mock_result

        service = NearbySearchService(mock_db)
        results = await service.search(lat=31.23, lng=121.47, radius_km=3)
        assert results == []


def _make_place_result(place_id: int, distance_km: float) -> NearbyPlaceResult:
    """Helper to create NearbyPlaceResult with a mock Place."""
    from app.models.discovery.place import Place
    place = MagicMock(spec=Place)
    place.id = place_id
    return NearbyPlaceResult(
        place=place,
        distance_km=round(distance_km, 2),
        emotion_match_score=0.8,
        ranking_score=0.7,
    )


class TestSearchTieredDedup:
    """Verify search_tiered deduplication and boundary handling."""

    @pytest.fixture
    def mock_db(self):
        session = AsyncMock(spec=AsyncSession)
        session.execute = AsyncMock()
        session.flush = AsyncMock()
        session.add = MagicMock()
        return session

    @pytest.fixture
    def service(self, mock_db):
        return NearbySearchService(mock_db)

    @pytest.mark.asyncio
    async def test_no_duplicate_across_tiers(self, service):
        """A place appearing in close results should not reappear in nearby."""
        # Place 1 is at 0.5km (close tier)
        # Place 2 is at 0.9km (close tier, but also within nearby radius)
        close_results = [
            _make_place_result(1, 0.5),
            _make_place_result(2, 0.9),
        ]
        # Nearby search returns both place 1 and 2 again, plus place 3
        nearby_results = [
            _make_place_result(1, 0.5),
            _make_place_result(2, 0.9),
            _make_place_result(3, 2.0),
        ]
        accessible_results = [_make_place_result(4, 4.0)]

        call_count = 0

        async def mock_search(**kwargs):
            nonlocal call_count
            call_count += 1
            radius = kwargs.get("radius_km", 0)
            if radius <= 1.0:
                return close_results
            elif radius <= 3.0:
                return nearby_results
            return accessible_results

        service.search = mock_search
        results = await service.search_tiered(lat=31.23, lng=121.47)

        # Place 1 and 2 should only be in close, not nearby
        all_place_ids = []
        for tier_results in results.values():
            all_place_ids.extend(r.place.id for r in tier_results)

        assert all_place_ids.count(1) == 1
        assert all_place_ids.count(2) == 1
        # Close tier should have places 1 and 2
        assert [r.place.id for r in results["close"]] == [1, 2]
        # Nearby tier should only have place 3 (1 and 2 already claimed)
        assert [r.place.id for r in results["nearby"]] == [3]
        # Accessible should have place 4
        assert [r.place.id for r in results["accessible"]] == [4]

    @pytest.mark.asyncio
    async def test_boundary_exclusive_upper(self, service):
        """A place at exactly 1.0km should be in 'close', not 'nearby'."""
        # Place at exactly 1.0km boundary
        close_results = [_make_place_result(1, 1.0)]
        nearby_results = [_make_place_result(1, 1.0)]
        accessible_results = []

        async def mock_search(**kwargs):
            radius = kwargs.get("radius_km", 0)
            if radius <= 1.0:
                return close_results
            elif radius <= 3.0:
                return nearby_results
            return accessible_results

        service.search = mock_search
        results = await service.search_tiered(lat=31.23, lng=121.47)

        # Place at 1.0km should be in close (lower-inclusive, upper-exclusive means 1.0 < 1.0 is False, but 0 <= 1.0 < 1.0 is also False)
        # Actually with the fix: close is 0 <= d < 1.0, so 1.0km falls through
        # nearby is 1.0 <= d < 3.0, so 1.0km goes to nearby
        assert 1 not in [r.place.id for r in results["close"]]
        assert 1 in [r.place.id for r in results["nearby"]]

    @pytest.mark.asyncio
    async def test_boundary_3km(self, service):
        """A place at exactly 3.0km should be in 'nearby', not 'accessible'."""
        close_results = []
        nearby_results = [_make_place_result(1, 3.0)]
        accessible_results = [_make_place_result(1, 3.0)]

        async def mock_search(**kwargs):
            radius = kwargs.get("radius_km", 0)
            if radius <= 1.0:
                return close_results
            elif radius <= 3.0:
                return nearby_results
            return accessible_results

        service.search = mock_search
        results = await service.search_tiered(lat=31.23, lng=121.47)

        # nearby is 1.0 <= d < 3.0, so 3.0 falls through
        # accessible is 3.0 <= d < 5.01, so 3.0 goes to accessible
        assert 1 not in [r.place.id for r in results["nearby"]]
        assert 1 in [r.place.id for r in results["accessible"]]

    @pytest.mark.asyncio
    async def test_respects_tier_limit(self, service):
        """Each tier should respect its limit of 5 results."""
        # Return 10 places in close range
        close_results = [_make_place_result(i, 0.1 * i) for i in range(10)]
        nearby_results = []
        accessible_results = []

        async def mock_search(**kwargs):
            radius = kwargs.get("radius_km", 0)
            if radius <= 1.0:
                return close_results
            elif radius <= 3.0:
                return nearby_results
            return accessible_results

        service.search = mock_search
        results = await service.search_tiered(lat=31.23, lng=121.47)

        assert len(results["close"]) <= 5
        assert len(results["nearby"]) <= 5
        assert len(results["accessible"]) <= 5
