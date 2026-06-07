"""Repository for InteractionLog — append-only event storage."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.infra.interaction_log import InteractionLog


class InteractionLogRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_event(
        self,
        *,
        session_id: int | None = None,
        user_id: int | None = None,
        trace_id: str | None = None,
        event_type: str,
        event_data: dict | None = None,
        severity: str = "info",
    ) -> InteractionLog:
        log = InteractionLog(
            session_id=session_id,
            user_id=user_id,
            trace_id=trace_id,
            event_type=event_type,
            event_data=event_data,
            severity=severity,
        )
        self.db.add(log)
        await self.db.flush()
        return log

    async def get_timeline(self, session_id: int) -> list[dict]:
        result = await self.db.execute(
            select(InteractionLog)
            .where(InteractionLog.session_id == session_id)
            .order_by(InteractionLog.created_at.asc())
        )
        rows = result.scalars().all()
        return [
            {
                "type": row.event_type,
                "at": row.created_at.isoformat() if row.created_at else "",
                "data": row.event_data or {},
            }
            for row in rows
        ]
