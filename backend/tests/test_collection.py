"""Tests for UserCollection — POI bookmarks and behavior state transitions."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone

from app.repositories.collection import CollectionRepository
from app.services.event_service import EventService, ALLOWED_EVENT_TYPES, _COLLECTION_STATE_TRANSITIONS


# ---------------------------------------------------------------------------
# Task 3.1: Collection repository unit tests
# ---------------------------------------------------------------------------


class TestCollectionRepository:
    """Unit tests for CollectionRepository methods."""

    @pytest.fixture
    def mock_db(self):
        session = AsyncMock()
        session.flush = AsyncMock()
        session.add = MagicMock()
        return session

    def _make_result(self, scalar_value=None, scalars_list=None):
        """Create a mock result object for SQLAlchemy execute()."""
        result = MagicMock()
        result.scalar_one_or_none.return_value = scalar_value
        if scalars_list is not None:
            scalars_mock = MagicMock()
            scalars_mock.all.return_value = scalars_list
            result.scalars.return_value = scalars_mock
        return result

    @pytest.fixture
    def repo(self, mock_db):
        return CollectionRepository(mock_db)

    @pytest.mark.asyncio
    async def test_create_collection(self, repo, mock_db):
        """Create a new collection and verify it's added to the session."""
        # Mock no existing active collection, no soft-deleted collection
        mock_db.execute = AsyncMock(
            side_effect=[
                self._make_result(scalar_value=None),  # get_active
                self._make_result(scalar_value=None),  # _get_soft_deleted
            ]
        )

        collection = await repo.create(user_id=1, place_id=10, session_id=5)

        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_duplicate_returns_existing(self, repo, mock_db):
        """Duplicate collection returns existing (idempotent)."""
        existing = MagicMock()
        existing.id = 42

        mock_db.execute = AsyncMock(return_value=self._make_result(scalar_value=existing))

        collection = await repo.create(user_id=1, place_id=10)

        # Should not add a new one
        mock_db.add.assert_not_called()
        assert collection.id == 42

    @pytest.mark.asyncio
    async def test_get_by_user(self, repo, mock_db):
        """Retrieve collections for a user."""
        c1 = MagicMock(collected_at=datetime(2026, 5, 22, tzinfo=timezone.utc))
        c2 = MagicMock(collected_at=datetime(2026, 5, 21, tzinfo=timezone.utc))

        mock_db.execute = AsyncMock(return_value=self._make_result(scalars_list=[c1, c2]))

        collections = await repo.get_by_user(user_id=1)

        assert len(collections) == 2

    @pytest.mark.asyncio
    async def test_soft_delete(self, repo, mock_db):
        """Soft-delete a collection."""
        collection = MagicMock()
        collection.id = 42

        mock_db.execute = AsyncMock(return_value=self._make_result(scalar_value=collection))

        result = await repo.soft_delete(user_id=1, collection_id=42)

        assert result is not None
        mock_db.flush.assert_called_once()

    @pytest.mark.asyncio
    async def test_soft_delete_not_found(self, repo, mock_db):
        """Soft-delete returns None when collection not found."""
        mock_db.execute = AsyncMock(return_value=self._make_result(scalar_value=None))

        result = await repo.soft_delete(user_id=1, collection_id=999)

        assert result is None

    @pytest.mark.asyncio
    async def test_get_by_ids(self, repo, mock_db):
        """Batch lookup returns set of collected place_ids."""
        mock_db.execute = AsyncMock(return_value=self._make_result(scalars_list=[10, 20]))

        result = await repo.get_by_ids(user_id=1, place_ids=[10, 20, 30])

        assert result == {10, 20}

    @pytest.mark.asyncio
    async def test_get_by_ids_empty(self, repo, mock_db):
        """Empty place_ids returns empty set."""
        result = await repo.get_by_ids(user_id=1, place_ids=[])
        assert result == set()

    @pytest.mark.asyncio
    async def test_create_reactivates_soft_deleted(self, repo, mock_db):
        """Save after unsave reactivates the soft-deleted row."""
        import datetime as _dt

        soft_deleted = MagicMock()
        soft_deleted.id = 42
        soft_deleted.soft_deleted_at = _dt.datetime(2026, 5, 20, tzinfo=timezone.utc)

        mock_db.execute = AsyncMock(
            side_effect=[
                self._make_result(scalar_value=None),  # get_active: no active
                self._make_result(scalar_value=soft_deleted),  # _get_soft_deleted: found
            ]
        )

        result = await repo.create(user_id=1, place_id=10, session_id=5)

        # Should NOT add a new row — reactivates existing
        mock_db.add.assert_not_called()
        assert result.id == 42
        assert result.session_id == 5
        # soft_deleted_at should be cleared
        assert result.soft_deleted_at is None
        mock_db.flush.assert_called_once()


# ---------------------------------------------------------------------------
# Task 3.2: Behavior state transition tests
# ---------------------------------------------------------------------------


class TestCollectionBehaviorTransitions:
    """Test behavior state transitions triggered by place_collected events."""

    def test_transition_rules_defined(self):
        """Verify all expected state transitions are defined."""
        assert _COLLECTION_STATE_TRANSITIONS["frozen"] == "resistant"
        assert _COLLECTION_STATE_TRANSITIONS["resistant"] == "activated"
        assert _COLLECTION_STATE_TRANSITIONS["activated"] == "exploring"
        # "exploring" should NOT be in transitions (handled separately)
        assert "exploring" not in _COLLECTION_STATE_TRANSITIONS

    def test_event_types_include_collection(self):
        """Verify collection event types are in the allowed set."""
        assert "place_collected" in ALLOWED_EVENT_TYPES
        assert "place_uncollected" in ALLOWED_EVENT_TYPES
        assert len(ALLOWED_EVENT_TYPES) >= 5

    @pytest.mark.asyncio
    async def test_frozen_to_resistant(self):
        """Frozen user collecting first place transitions to resistant."""
        mock_db = AsyncMock()
        mock_db.flush = AsyncMock()

        state = MagicMock()
        state.current_state = "frozen"
        state.momentum = -0.2
        state.resistance_level = 0.8
        state.activation_capacity = 0.2

        behavior_repo = AsyncMock()
        behavior_repo.get_by_user_id = AsyncMock(return_value=state)
        behavior_repo.upsert = AsyncMock()

        with patch(
            "app.services.event_service.BehaviorStateRepository",
            return_value=behavior_repo,
        ):
            event_service = EventService(mock_db)
            await event_service._handle_collection_behavior(user_id=1)

            behavior_repo.upsert.assert_called_once()
            call_kwargs = behavior_repo.upsert.call_args[1]
            assert call_kwargs["current_state"] == "resistant"

    @pytest.mark.asyncio
    async def test_resistant_to_activated(self):
        """Resistant user collecting second place transitions to activated."""
        mock_db = AsyncMock()

        state = MagicMock()
        state.current_state = "resistant"
        state.momentum = 0.1
        state.resistance_level = 0.5
        state.activation_capacity = 0.5

        behavior_repo = AsyncMock()
        behavior_repo.get_by_user_id = AsyncMock(return_value=state)
        behavior_repo.upsert = AsyncMock()

        with patch(
            "app.services.event_service.BehaviorStateRepository",
            return_value=behavior_repo,
        ):
            event_service = EventService(mock_db)
            await event_service._handle_collection_behavior(user_id=1)

            call_kwargs = behavior_repo.upsert.call_args[1]
            assert call_kwargs["current_state"] == "activated"

    @pytest.mark.asyncio
    async def test_activated_to_exploring(self):
        """Activated user collecting third place transitions to exploring."""
        mock_db = AsyncMock()

        state = MagicMock()
        state.current_state = "activated"
        state.momentum = 0.3
        state.resistance_level = 0.3
        state.activation_capacity = 0.7

        behavior_repo = AsyncMock()
        behavior_repo.get_by_user_id = AsyncMock(return_value=state)
        behavior_repo.upsert = AsyncMock()

        with patch(
            "app.services.event_service.BehaviorStateRepository",
            return_value=behavior_repo,
        ):
            event_service = EventService(mock_db)
            await event_service._handle_collection_behavior(user_id=1)

            call_kwargs = behavior_repo.upsert.call_args[1]
            assert call_kwargs["current_state"] == "exploring"

    @pytest.mark.asyncio
    async def test_exploring_stays_and_momentum_increments(self):
        """Already exploring user stays exploring with momentum boost."""
        mock_db = AsyncMock()

        state = MagicMock()
        state.current_state = "exploring"
        state.momentum = 0.5
        state.resistance_level = 0.1
        state.activation_capacity = 0.9

        behavior_repo = AsyncMock()
        behavior_repo.get_by_user_id = AsyncMock(return_value=state)
        behavior_repo.upsert = AsyncMock()

        with patch(
            "app.services.event_service.BehaviorStateRepository",
            return_value=behavior_repo,
        ):
            event_service = EventService(mock_db)
            await event_service._handle_collection_behavior(user_id=1)

            call_kwargs = behavior_repo.upsert.call_args[1]
            assert call_kwargs["current_state"] == "exploring"
            assert call_kwargs["momentum"] == 0.55  # +0.05

    @pytest.mark.asyncio
    async def test_first_collection_creates_resistant_state(self):
        """User with no behavior state gets resistant state on first collection."""
        mock_db = AsyncMock()

        behavior_repo = AsyncMock()
        behavior_repo.get_by_user_id = AsyncMock(return_value=None)
        behavior_repo.upsert = AsyncMock()

        with patch(
            "app.services.event_service.BehaviorStateRepository",
            return_value=behavior_repo,
        ):
            event_service = EventService(mock_db)
            await event_service._handle_collection_behavior(user_id=1)

            call_kwargs = behavior_repo.upsert.call_args[1]
            assert call_kwargs["current_state"] == "resistant"
            assert call_kwargs["momentum"] == 0.1
            assert call_kwargs["activation_capacity"] == 0.6
