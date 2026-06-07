"""Integration tests for repository layer — requires PostgreSQL test DB."""

import pytest

from app.enums import SessionStatus
from app.models import User, EmotionSession
from app.repositories.emotion_session import EmotionSessionRepository
from app.repositories.recommendation import RecommendationRepository


@pytest.mark.integration
class TestEmotionSessionRepository:

    async def _create_user(self, db) -> User:
        user = User(nickname="test_user", is_active=True)
        db.add(user)
        await db.flush()
        return user

    async def test_create_session(self, db_session):
        user = await self._create_user(db_session)
        repo = EmotionSessionRepository(db_session)
        session = await repo.create(
            user_id=user.id,
            trace_id="tid-001",
            correlation_id="cid-001",
            request_id="rid-001",
        )
        assert session.id is not None
        assert session.status == SessionStatus.CREATED
        assert session.trace_id == "tid-001"
        assert session.correlation_id == "cid-001"
        assert session.request_id == "rid-001"

    async def test_get_by_id(self, db_session):
        user = await self._create_user(db_session)
        repo = EmotionSessionRepository(db_session)
        session = await repo.create(user_id=user.id, trace_id="tid")
        found = await repo.get_by_id(session.id)
        assert found is not None
        assert found.id == session.id

    async def test_get_by_id_not_found(self, db_session):
        repo = EmotionSessionRepository(db_session)
        found = await repo.get_by_id(99999)
        assert found is None

    async def test_get_by_public_id(self, db_session):
        user = await self._create_user(db_session)
        repo = EmotionSessionRepository(db_session)
        session = await repo.create(user_id=user.id, trace_id="tid")
        found = await repo.get_by_public_id(str(session.public_id))
        assert found is not None
        assert found.id == session.id

    async def test_get_by_public_id_not_found(self, db_session):
        repo = EmotionSessionRepository(db_session)
        found = await repo.get_by_public_id("00000000-0000-0000-0000-000000000000")
        assert found is None

    async def test_update_status_analyzing(self, db_session):
        user = await self._create_user(db_session)
        repo = EmotionSessionRepository(db_session)
        session = await repo.create(user_id=user.id, trace_id="tid")
        await repo.update_status(session, SessionStatus.ANALYZING)
        assert session.status == SessionStatus.ANALYZING

    async def test_update_status_reasoning_sets_analyzed_at(self, db_session):
        user = await self._create_user(db_session)
        repo = EmotionSessionRepository(db_session)
        session = await repo.create(user_id=user.id, trace_id="tid")
        await repo.update_status(session, SessionStatus.REASONING)
        assert session.analyzed_at is not None

    async def test_update_status_generating_sets_reasoned_at(self, db_session):
        user = await self._create_user(db_session)
        repo = EmotionSessionRepository(db_session)
        session = await repo.create(user_id=user.id, trace_id="tid")
        await repo.update_status(session, SessionStatus.GENERATING)
        assert session.reasoned_at is not None

    async def test_update_status_completed(self, db_session):
        user = await self._create_user(db_session)
        repo = EmotionSessionRepository(db_session)
        session = await repo.create(user_id=user.id, trace_id="tid")
        await repo.update_status(session, SessionStatus.COMPLETED)
        assert session.generated_at is not None
        assert session.completed_at is not None

    async def test_update_status_failed(self, db_session):
        user = await self._create_user(db_session)
        repo = EmotionSessionRepository(db_session)
        session = await repo.create(user_id=user.id, trace_id="tid")
        await repo.update_status(session, SessionStatus.FAILED, "something broke")
        assert session.completed_at is not None
        assert session.error_message == "something broke"


@pytest.mark.integration
class TestRecommendationRepository:

    async def _create_session(self, db) -> tuple[int, int]:
        user = User(nickname="test_user", is_active=True)
        db.add(user)
        await db.flush()
        session = EmotionSession(
            user_id=user.id,
            trace_id="tid",
            status=SessionStatus.CREATED,
        )
        db.add(session)
        await db.flush()
        return session.id, user.id

    async def test_create_recommendation(self, db_session):
        session_id, user_id = await self._create_session(db_session)
        repo = RecommendationRepository(db_session)
        rec = await repo.create(
            session_id=session_id,
            user_id=user_id,
            strategy_used="emotional_comfort",
            total_items=2,
        )
        assert rec.id is not None
        assert rec.strategy_used == "emotional_comfort"
        assert rec.total_items == 2

    async def test_get_by_id(self, db_session):
        session_id, user_id = await self._create_session(db_session)
        repo = RecommendationRepository(db_session)
        rec = await repo.create(
            session_id=session_id,
            user_id=user_id,
            strategy_used="test",
            total_items=1,
        )
        found = await repo.get_by_id(rec.id)
        assert found is not None
        assert found.id == rec.id

    async def test_get_by_id_not_found(self, db_session):
        repo = RecommendationRepository(db_session)
        found = await repo.get_by_id(99999)
        assert found is None

    async def test_get_by_session_id(self, db_session):
        session_id, user_id = await self._create_session(db_session)
        repo = RecommendationRepository(db_session)
        rec = await repo.create(
            session_id=session_id,
            user_id=user_id,
            strategy_used="test",
            total_items=1,
        )
        found = await repo.get_by_session_id(session_id)
        assert found is not None
        assert found.id == rec.id

    async def test_get_by_session_id_not_found(self, db_session):
        repo = RecommendationRepository(db_session)
        found = await repo.get_by_session_id(99999)
        assert found is None
