"""Tests for PlaceTagRepository."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from app.repositories.place_tag import PlaceTagRepository


@pytest.fixture
def repo(mock_db):
    return PlaceTagRepository(mock_db)


@pytest.mark.asyncio
async def test_get_contextual_attrs(repo, mock_db):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = {"atmosphere": "quiet"}
    mock_db.execute = AsyncMock(return_value=mock_result)

    attrs = await repo.get_contextual_attrs(42)

    assert attrs == {"atmosphere": "quiet"}


@pytest.mark.asyncio
async def test_get_contextual_attrs_none(repo, mock_db):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=mock_result)

    attrs = await repo.get_contextual_attrs(999)

    assert attrs is None


@pytest.mark.asyncio
async def test_update_contextual_attrs_not_found(repo, mock_db):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=mock_result)

    result = await repo.update_contextual_attrs(999, {"atmosphere": "quiet"})

    assert result is None
    mock_db.flush.assert_not_called()


@pytest.mark.asyncio
async def test_get_all_by_place(repo, mock_db):
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_db.execute = AsyncMock(return_value=mock_result)

    result = await repo.get_all_by_place(42)

    assert result == []
