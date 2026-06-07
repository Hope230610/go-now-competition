"""Experiment API endpoints — status and admin operations."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.experiment import ExperimentStatusResponse
from app.services.experiment.experiment_service import ExperimentService
from app.services.experiment.analysis import compute_variant_metrics

router = APIRouter()


@router.get("/status", response_model=ExperimentStatusResponse)
async def experiment_status(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return active experiment status, variant counts, and behavioral metrics.

    Read-only admin endpoint for monitoring experiment progress.
    """
    service = ExperimentService(db)
    config = await service.get_active_experiment()

    if config is None:
        return ExperimentStatusResponse(
            active=False,
            experiment_id=None,
            variants=[],
            assignment_counts={},
            metrics={},
        )

    counts = await service.get_assignment_counts()
    metrics = await compute_variant_metrics(db, config.experiment_id)

    return ExperimentStatusResponse(
        active=config.is_active,
        experiment_id=config.experiment_id,
        name=config.name,
        hypothesis=config.hypothesis,
        variants=config.variants,
        min_sample_size=config.min_sample_size,
        assignment_counts=counts.get("counts", {}),
        metrics=metrics,
    )
