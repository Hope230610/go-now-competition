"""ActionSessionRepository — CRUD for action lifecycle sessions."""

from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession, ActionState


class ActionSessionRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        *,
        user_id: int,
        emotion_session_id: int,
        place_id: int | None = None,
        place_name: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
    ) -> ActionSession:
        session = ActionSession(
            user_id=user_id,
            emotion_session_id=emotion_session_id,
            place_id=place_id,
            place_name=place_name,
            latitude=latitude,
            longitude=longitude,
            action_state=ActionState.NAVIGATING.value,
        )
        self.db.add(session)
        await self.db.flush()
        return session

    async def get_by_public_id(self, public_id: str | uuid.UUID) -> ActionSession | None:
        stmt = select(ActionSession).where(ActionSession.public_id == public_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_emotion_session(
        self, emotion_session_id: int
    ) -> ActionSession | None:
        stmt = (
            select(ActionSession)
            .where(ActionSession.emotion_session_id == emotion_session_id)
            .order_by(ActionSession.created_at.desc())
            .limit(1)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_by_user(self, user_id: int) -> ActionSession | None:
        """Get the most recent non-terminal action session for a user."""
        stmt = (
            select(ActionSession)
            .where(
                ActionSession.user_id == user_id,
                ActionSession.action_state.in_([
                    ActionState.NAVIGATING.value,
                    ActionState.DEPARTED.value,
                    ActionState.ARRIVED.value,
                ]),
            )
            .order_by(ActionSession.created_at.desc())
            .limit(1)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def transition_state(
        self,
        action_session: ActionSession,
        target_state: ActionState,
    ) -> bool:
        """Transition action session to target state. Returns True if valid."""
        if not action_session.can_transition_to(target_state):
            return False

        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)

        action_session.action_state = target_state.value

        # Set the corresponding timestamp
        state_time_map = {
            ActionState.NAVIGATING: None,  # set at creation
            ActionState.DEPARTED: "departure_confirmed_at",
            ActionState.ARRIVED: "arrival_confirmed_at",
            ActionState.ABANDONED: "abandoned_at",
            ActionState.REFLECTED: "reflected_at",
        }
        attr = state_time_map.get(target_state)
        if attr:
            setattr(action_session, attr, now)

        await self.db.flush()
        return True

    async def auto_abandon_stale(self, hours: int = 4) -> int:
        """Auto-abandon sessions older than `hours` that are still active.

        Returns count of abandoned sessions.
        """
        from datetime import datetime, timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        stmt = (
            update(ActionSession)
            .where(
                ActionSession.action_state.in_([
                    ActionState.NAVIGATING.value,
                    ActionState.DEPARTED.value,
                ]),
                ActionSession.navigation_opened_at < cutoff,
            )
            .values(
                action_state=ActionState.ABANDONED.value,
                abandoned_at=datetime.now(timezone.utc),
            )
        )
        result = await self.db.execute(stmt)
        await self.db.flush()
        return result.rowcount
