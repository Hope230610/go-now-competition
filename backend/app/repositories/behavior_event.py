"""Repository for UserBehaviorEvent — atomic behavior event persistence."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.behavior_event import UserBehaviorEvent


class BehaviorEventRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_event(
        self,
        *,
        user_id: int,
        session_id: int | None = None,
        event_type: str,
        place_id: int | None = None,
        device_id: str | None = None,
        event_data: dict | None = None,
    ) -> UserBehaviorEvent:
        event = UserBehaviorEvent(
            user_id=user_id,
            session_id=session_id,
            event_type=event_type,
            place_id=place_id,
            device_id=device_id,
            event_data=event_data,
        )
        self.db.add(event)
        await self.db.flush()
        return event

    async def get_by_user(
        self,
        user_id: int,
        *,
        event_type: str | None = None,
        place_id: int | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> list[UserBehaviorEvent]:
        stmt = select(UserBehaviorEvent).where(
            UserBehaviorEvent.user_id == user_id
        )

        if event_type is not None:
            stmt = stmt.where(UserBehaviorEvent.event_type == event_type)
        if place_id is not None:
            stmt = stmt.where(UserBehaviorEvent.place_id == place_id)
        if date_from is not None:
            stmt = stmt.where(UserBehaviorEvent.created_at >= date_from)
        if date_to is not None:
            stmt = stmt.where(UserBehaviorEvent.created_at <= date_to)

        stmt = stmt.order_by(UserBehaviorEvent.created_at.desc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def count_by_user(
        self,
        user_id: int,
        *,
        event_type: str | None = None,
    ) -> int:
        stmt = select(func.count()).select_from(UserBehaviorEvent).where(
            UserBehaviorEvent.user_id == user_id
        )
        if event_type is not None:
            stmt = stmt.where(UserBehaviorEvent.event_type == event_type)
        result = await self.db.execute(stmt)
        return result.scalar() or 0
