"""Minimal repository for EmotionSession."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import SessionStatus
from app.models import EmotionSession


class EmotionSessionRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        user_id: int,
        trace_id: str,
        correlation_id: str | None = None,
        request_id: str | None = None,
    ) -> EmotionSession:
        session = EmotionSession(
            user_id=user_id,
            status=SessionStatus.CREATED,
            trace_id=trace_id,
            correlation_id=correlation_id,
            request_id=request_id,
        )
        self.db.add(session)
        await self.db.flush()
        return session

    async def get_by_id(self, session_id: int) -> EmotionSession | None:
        result = await self.db.execute(
            select(EmotionSession).where(EmotionSession.id == session_id)
        )
        return result.scalar_one_or_none()

    async def get_by_public_id(self, public_id: str) -> EmotionSession | None:
        result = await self.db.execute(
            select(EmotionSession).where(EmotionSession.public_id == public_id)
        )
        return result.scalar_one_or_none()

    async def update_status(
        self, session: EmotionSession, status: SessionStatus, error_message: str | None = None
    ) -> EmotionSession:
        from datetime import datetime, timezone

        session.status = status
        now = datetime.now(timezone.utc)

        if status == SessionStatus.ANALYZING:
            pass  # already created
        elif status == SessionStatus.REASONING:
            session.analyzed_at = now
        elif status == SessionStatus.GENERATING:
            session.reasoned_at = now
        elif status == SessionStatus.COMPLETED:
            session.generated_at = now
            session.completed_at = now
        elif status == SessionStatus.FAILED:
            session.completed_at = now
            session.error_message = error_message
        elif status == SessionStatus.ACTIVE:
            session.completed_at = now
        elif status == SessionStatus.FEEDBACK_PENDING:
            pass  # feedback collection window
        elif status == SessionStatus.CLOSED:
            session.completed_at = now

        await self.db.flush()
        return session
