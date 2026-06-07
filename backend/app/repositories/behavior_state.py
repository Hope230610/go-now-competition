"""Repository for UserBehaviorState — cross-session behavioral state."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.user_behavior_state import UserBehaviorState


class BehaviorStateRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_user_id(self, user_id: int) -> UserBehaviorState | None:
        result = await self.db.execute(
            select(UserBehaviorState).where(UserBehaviorState.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def upsert(
        self,
        user_id: int,
        *,
        current_state: str,
        momentum: float,
        resistance_level: float,
        activation_capacity: float,
        last_emotion: str | None = None,
        last_archetype: str | None = None,
        last_intervention: str | None = None,
        recent_patterns: list | None = None,
        trajectory: list | None = None,
        success_signal: float = 0.0,
        fatigue_level: float = 0.0,
        last_policy: str | None = None,
    ) -> UserBehaviorState:
        """Insert or update behavioral state for a user."""
        from datetime import datetime, timezone

        stmt = pg_insert(UserBehaviorState).values(
            user_id=user_id,
            current_state=current_state,
            momentum=momentum,
            resistance_level=resistance_level,
            activation_capacity=activation_capacity,
            last_emotion=last_emotion,
            last_archetype=last_archetype,
            last_intervention=last_intervention,
            recent_patterns=recent_patterns or [],
            trajectory=trajectory or [],
            success_signal=success_signal,
            fatigue_level=fatigue_level,
            last_policy=last_policy,
            last_policy_at=datetime.now(timezone.utc) if last_policy else None,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["user_id"],
            set_={
                "current_state": stmt.excluded.current_state,
                "momentum": stmt.excluded.momentum,
                "resistance_level": stmt.excluded.resistance_level,
                "activation_capacity": stmt.excluded.activation_capacity,
                "last_emotion": stmt.excluded.last_emotion,
                "last_archetype": stmt.excluded.last_archetype,
                "last_intervention": stmt.excluded.last_intervention,
                "recent_patterns": stmt.excluded.recent_patterns,
                "trajectory": stmt.excluded.trajectory,
                "success_signal": stmt.excluded.success_signal,
                "fatigue_level": stmt.excluded.fatigue_level,
                "last_policy": stmt.excluded.last_policy,
                "last_policy_at": stmt.excluded.last_policy_at,
            },
        )
        await self.db.execute(stmt)
        await self.db.flush()

        # Expire to force re-read from DB — JSONB columns (trajectory,
        # recent_patterns) can return stale in-memory values after
        # PostgreSQL ON CONFLICT DO UPDATE without explicit expiry.
        result = await self.db.execute(
            select(UserBehaviorState).where(UserBehaviorState.user_id == user_id)
        )
        obj = result.scalar_one()
        self.db.expire(obj)
        # Re-fetch with expired state to get fresh DB values
        result2 = await self.db.execute(
            select(UserBehaviorState).where(UserBehaviorState.user_id == user_id)
        )
        return result2.scalar_one()
