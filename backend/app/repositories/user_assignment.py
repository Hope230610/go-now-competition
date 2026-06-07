"""Repository for UserAssignment — variant assignment storage."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.experiment.user_assignment import UserAssignment


class UserAssignmentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_assignment(
        self, user_id: int, experiment_config_id: int
    ) -> UserAssignment | None:
        """Get existing assignment for a user in an experiment."""
        result = await self.db.execute(
            select(UserAssignment).where(
                UserAssignment.user_id == user_id,
                UserAssignment.experiment_config_id == experiment_config_id,
            )
        )
        return result.scalar_one_or_none()

    async def create_assignment(
        self,
        *,
        user_id: int,
        experiment_config_id: int,
        variant: str,
        hash_bucket: int,
    ) -> UserAssignment:
        """Create a new user-variant assignment."""
        assignment = UserAssignment(
            user_id=user_id,
            experiment_config_id=experiment_config_id,
            variant=variant,
            hash_bucket=hash_bucket,
        )
        self.db.add(assignment)
        await self.db.flush()
        return assignment

    async def count_by_variant(self, experiment_config_id: int) -> dict[str, int]:
        """Count users assigned to each variant."""
        result = await self.db.execute(
            select(UserAssignment.variant, UserAssignment.id)
            .where(UserAssignment.experiment_config_id == experiment_config_id)
        )
        counts: dict[str, int] = {}
        for variant, _ in result.all():
            counts[variant] = counts.get(variant, 0) + 1
        return counts
