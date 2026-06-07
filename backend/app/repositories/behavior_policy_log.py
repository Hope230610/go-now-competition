"""Repository for BehaviorPolicyLog — policy decision audit trail."""

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.behavior_policy_log import BehaviorPolicyLog


class BehaviorPolicyLogRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def update_outcome(
        self,
        session_id: int,
        *,
        went_outcome: bool | None,
        satisfaction: int | None,
        mood_after: str | None,
    ) -> None:
        """Backfill outcome fields on BehaviorPolicyLog after feedback submission."""
        stmt = (
            update(BehaviorPolicyLog)
            .where(BehaviorPolicyLog.session_id == session_id)
            .values(
                went_outcome=went_outcome,
                satisfaction=satisfaction,
                mood_after=mood_after,
            )
        )
        await self.db.execute(stmt)
        await self.db.flush()
