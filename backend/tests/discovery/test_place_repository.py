"""Tests for PlaceRepository — find, nearby, upsert."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.place_repository import PlaceRepository


@pytest.fixture
def mock_db():
    session = AsyncMock(spec=AsyncSession)
    session.flush = AsyncMock()
    session.add = MagicMock()
    session.execute = AsyncMock()
    return session


@pytest.fixture
def repo(mock_db):
    return PlaceRepository(mock_db)


def _mock_result(scalar_one=None, scalars_all=None, all_rows=None):
    """Build a mock result that supports both scalar_one_or_none and .all()."""
    result = MagicMock()
    result.scalar_one_or_none.return_value = scalar_one
    if scalars_all is not None:
        result.scalars.return_value.all.return_value = scalars_all
    if all_rows is not None:
        result.all.return_value = all_rows
    return result


def _make_place(**kwargs):
    """Create a mock Place with configurable attributes."""
    place = MagicMock()
    for k, v in kwargs.items():
        setattr(place, k, v)
    return place


class TestPlaceRepository:
    @pytest.mark.asyncio
    async def test_find_by_id(self, repo, mock_db):
        mock_place = _make_place(id=1, name="Test Place")
        mock_db.execute.return_value = _mock_result(scalar_one=mock_place)

        place = await repo.find_by_id(1)
        assert place is not None
        assert place.name == "Test Place"

    @pytest.mark.asyncio
    async def test_find_by_id_not_found(self, repo, mock_db):
        mock_db.execute.return_value = _mock_result(scalar_one=None)

        place = await repo.find_by_id(999)
        assert place is None

    @pytest.mark.asyncio
    async def test_find_by_city(self, repo, mock_db):
        places = [_make_place(name="Place A"), _make_place(name="Place B")]
        mock_db.execute.return_value = _mock_result(scalars_all=places)

        result = await repo.find_by_city(city_id=1, limit=10)
        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_upsert_from_poi_creates_new(self, repo, mock_db):
        from unittest.mock import patch

        poi_data = {
            "name": "武康路咖啡馆",
            "latitude": 31.21,
            "longitude": 121.44,
            "place_type": "咖啡厅",
            "poi_source": "amap",
            "poi_source_id": "B0FFH3QGK3",
        }

        # Mock select() to return a chainable query that returns no existing place
        mock_query = MagicMock()
        mock_query.where.return_value = mock_query
        mock_db.execute.return_value = _mock_result(scalar_one=None)

        # Mock Place constructor
        mock_place = _make_place(name="武康路咖啡馆")

        with (
            patch("app.repositories.place_repository.select", return_value=mock_query),
            patch("app.repositories.place_repository.Place", return_value=mock_place),
        ):
            place = await repo.upsert_from_poi(poi_data, city_id=1)
            assert place.name == "武康路咖啡馆"
            mock_db.add.assert_called_once()

    @pytest.mark.asyncio
    async def test_upsert_from_poi_updates_existing(self, repo, mock_db):
        existing = _make_place(id=1, name="Old Name")
        mock_db.execute.return_value = _mock_result(scalar_one=existing)

        poi_data = {
            "name": "新名称",
            "latitude": 31.21,
            "longitude": 121.44,
            "place_type": "咖啡厅",
            "poi_source": "amap",
            "poi_source_id": "B001",
        }
        place = await repo.upsert_from_poi(poi_data, city_id=1)
        assert place.name == "新名称"
        mock_db.add.assert_not_called()
