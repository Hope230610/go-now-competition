"""Repository for ExperimentConfig — experiment lifecycle queries."""

from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.experiment.experiment_config import ExperimentConfig


class ExperimentConfigRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_active_experiment(self) -> ExperimentConfig | None:
        """Get the currently active experiment."""
        now = datetime.now(timezone.utc)
        result = await self.db.execute(
            select(ExperimentConfig)
            .where(
                ExperimentConfig.is_active == True,  # noqa: E712
                ExperimentConfig.start_date <= now,
                ExperimentConfig.end_date >= now,
            )
            .order_by(ExperimentConfig.start_date.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_by_experiment_id(self, experiment_id: str) -> ExperimentConfig | None:
        """Get experiment by its string identifier."""
        result = await self.db.execute(
            select(ExperimentConfig).where(
                ExperimentConfig.experiment_id == experiment_id
            )
        )
        return result.scalar_one_or_none()

    async def create_experiment(
        self,
        *,
        experiment_id: str,
        name: str,
        hypothesis: str,
        start_date: datetime,
        end_date: datetime,
        variants: list[dict],
        min_sample_size: int = 20,
        is_active: bool = True,
    ) -> ExperimentConfig:
        """Create a new experiment configuration."""
        config = ExperimentConfig(
            experiment_id=experiment_id,
            name=name,
            hypothesis=hypothesis,
            start_date=start_date,
            end_date=end_date,
            variants=variants,
            min_sample_size=min_sample_size,
            is_active=is_active,
        )
        self.db.add(config)
        await self.db.flush()
        return config

    async def deactivate_experiment(self, experiment_id: str) -> None:
        """Deactivate an experiment."""
        await self.db.execute(
            update(ExperimentConfig)
            .where(ExperimentConfig.experiment_id == experiment_id)
            .values(is_active=False)
        )
        await self.db.flush()
