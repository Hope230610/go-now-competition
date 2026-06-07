"""Tests for BehaviorEventService."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.behavior_event_service import BehaviorEventService


@pytest.fixture
def service(mock_db):
    return BehaviorEventService(mock_db)


@pytest.mark.asyncio
async def test_record_event_valid(service, mock_db):
    mock_event = MagicMock()
    mock_event.id = 1
    mock_event.public_id = "test-uuid"

    with patch.object(
        service._repo, "create_event", new_callable=AsyncMock
    ) as mock_create:
        mock_create.return_value = mock_event
        result = await service.record_event(
            user_id=1,
            event_type="visit",
            session_id=10,
            place_id=42,
        )

    assert result["event_id"] == 1
    assert result["acknowledged"] is True
    mock_create.assert_called_once()


@pytest.mark.asyncio
async def test_record_event_invalid_type(service):
    with pytest.raises(ValueError, match="Invalid event_type"):
        await service.record_event(
            user_id=1,
            event_type="unknown_action",
        )


@pytest.mark.asyncio
async def test_record_event_with_device(service, mock_db):
    mock_event = MagicMock()
    mock_event.id = 2

    with patch.object(
        service._repo, "create_event", new_callable=AsyncMock
    ) as mock_create:
        mock_create.return_value = mock_event
        result = await service.record_event(
            user_id=1,
            event_type="save",
            device_id="ios-abc123",
            event_data={"source": "manual"},
        )

    assert result["acknowledged"] is True
    call_kwargs = mock_create.call_args[1]
    assert call_kwargs["device_id"] == "ios-abc123"
    assert call_kwargs["event_data"] == {"source": "manual"}


@pytest.mark.asyncio
async def test_record_event_all_valid_types(service, mock_db):
    mock_event = MagicMock()
    mock_event.id = 1

    valid_types = ["visit", "save", "unsave", "click_through", "dwell", "dismiss"]

    with patch.object(
        service._repo, "create_event", new_callable=AsyncMock
    ) as mock_create:
        mock_create.return_value = mock_event
        for event_type in valid_types:
            result = await service.record_event(
                user_id=1,
                event_type=event_type,
            )
            assert result["acknowledged"] is True
