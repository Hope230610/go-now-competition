"""Experiment Runtime API endpoints — v1 behavioral experiment management.

Provides: experiment CRUD, lifecycle transitions, attribution queries,
learning reports, and governance review workflows.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.experiment_runtime import (
    ExperimentDefinitionCreate,
    ExperimentDefinitionResponse,
    ExperimentLifecycleResponse,
    ExperimentStatusResponse,
    AttributionRecordResponse,
    LearningInsightResponse,
    InsightReviewRequest,
)
from app.services.experiment.experiment_runtime import ExperimentRuntimeService
from app.services.experiment.attribution_service import AttributionService
from app.services.experiment.behavioral_learning import BehavioralLearningService
from app.services.experiment.learning_report_generator import (
    LearningReportGenerator,
    FORBIDDEN_METRICS,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Experiment CRUD
# ---------------------------------------------------------------------------

@router.post("", response_model=ExperimentDefinitionResponse)
async def create_experiment(
    body: ExperimentDefinitionCreate,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Create a new behavioral experiment definition."""
    service = ExperimentRuntimeService(db)
    try:
        definition = await service.create_experiment(
            experiment_id=body.experiment_id,
            name=body.name,
            hypothesis=body.hypothesis,
            dimension=body.dimension,
            start_date=body.start_date,
            end_date=body.end_date,
            variants=[v.model_dump() for v in body.variants],
            min_sample_size=body.min_sample_size,
            created_by=body.created_by,
        )
        await db.commit()
        return ExperimentDefinitionResponse.model_validate(definition)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/{experiment_id}", response_model=ExperimentStatusResponse)
async def get_experiment_status(
    experiment_id: str,
    db: AsyncSession = Depends(get_async_session),
):
    """Get experiment status with variant counts."""
    service = ExperimentRuntimeService(db)
    counts = await service.get_assignment_counts(experiment_id)
    if counts.get("experiment") is None:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return ExperimentStatusResponse(
        experiment_id=experiment_id,
        name=counts.get("experiment", ""),
        dimension=counts.get("dimension", ""),
        status=counts.get("status", ""),
        variant_counts=counts.get("variants", {}),
        min_sample_size=counts.get("min_sample_size", 30),
        start_date=datetime.now(timezone.utc),
        end_date=datetime.now(timezone.utc),
    )


# ---------------------------------------------------------------------------
# Lifecycle transitions
# ---------------------------------------------------------------------------

@router.post("/{experiment_id}/activate", response_model=ExperimentLifecycleResponse)
async def activate_experiment(
    experiment_id: str,
    db: AsyncSession = Depends(get_async_session),
):
    """Activate an experiment. Enforces dimension-level exclusivity."""
    service = ExperimentRuntimeService(db)
    try:
        definition = await service.activate_experiment(experiment_id)
        await db.commit()
        return ExperimentLifecycleResponse(
            experiment_id=experiment_id,
            previous_status="draft",
            new_status="active",
            transitioned_at=datetime.now(timezone.utc),
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/{experiment_id}/pause", response_model=ExperimentLifecycleResponse)
async def pause_experiment(
    experiment_id: str,
    db: AsyncSession = Depends(get_async_session),
):
    """Pause an active experiment."""
    service = ExperimentRuntimeService(db)
    try:
        definition = await service.pause_experiment(experiment_id)
        await db.commit()
        return ExperimentLifecycleResponse(
            experiment_id=experiment_id,
            previous_status="active",
            new_status="paused",
            transitioned_at=datetime.now(timezone.utc),
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/{experiment_id}/complete", response_model=ExperimentLifecycleResponse)
async def complete_experiment(
    experiment_id: str,
    db: AsyncSession = Depends(get_async_session),
):
    """Complete an experiment."""
    service = ExperimentRuntimeService(db)
    try:
        definition = await service.complete_experiment(experiment_id)
        await db.commit()
        return ExperimentLifecycleResponse(
            experiment_id=experiment_id,
            previous_status=definition.status if definition else "active",
            new_status="completed",
            transitioned_at=datetime.now(timezone.utc),
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/{experiment_id}/archive", response_model=ExperimentLifecycleResponse)
async def archive_experiment(
    experiment_id: str,
    db: AsyncSession = Depends(get_async_session),
):
    """Archive a completed experiment."""
    service = ExperimentRuntimeService(db)
    try:
        definition = await service.archive_experiment(experiment_id)
        await db.commit()
        return ExperimentLifecycleResponse(
            experiment_id=experiment_id,
            previous_status="completed",
            new_status="archived",
            transitioned_at=datetime.now(timezone.utc),
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


# ---------------------------------------------------------------------------
# Attribution queries
# ---------------------------------------------------------------------------

@router.get("/{experiment_id}/attributions", response_model=list[AttributionRecordResponse])
async def get_experiment_attributions(
    experiment_id: str,
    db: AsyncSession = Depends(get_async_session),
):
    """Get all attribution records for an experiment."""
    from app.models.experiment.experiment_definition import ExperimentDefinition
    from sqlalchemy import select

    result = await db.execute(
        select(ExperimentDefinition).where(
            ExperimentDefinition.experiment_id == experiment_id
        )
    )
    definition = result.scalar_one_or_none()
    if definition is None:
        raise HTTPException(status_code=404, detail="Experiment not found")

    service = AttributionService(db)
    records = await service.get_attributions_for_experiment(definition.id)
    return [AttributionRecordResponse.model_validate(r) for r in records]


# ---------------------------------------------------------------------------
# Learning reports
# ---------------------------------------------------------------------------

@router.get("/{experiment_id}/learning-report", response_model=LearningInsightResponse)
async def get_learning_report(
    experiment_id: str,
    db: AsyncSession = Depends(get_async_session),
):
    """Get or generate the latest learning report for an experiment."""
    from app.models.experiment.experiment_definition import ExperimentDefinition
    from app.models.experiment.learning_insight import LearningInsight
    from sqlalchemy import select

    result = await db.execute(
        select(ExperimentDefinition).where(
            ExperimentDefinition.experiment_id == experiment_id
        )
    )
    definition = result.scalar_one_or_none()
    if definition is None:
        raise HTTPException(status_code=404, detail="Experiment not found")

    # Try to get existing report first
    report_result = await db.execute(
        select(LearningInsight).where(
            LearningInsight.experiment_definition_id == definition.id
        ).order_by(LearningInsight.created_at.desc()).limit(1)
    )
    existing = report_result.scalar_one_or_none()
    if existing:
        return LearningInsightResponse.model_validate(existing)

    # Generate new report
    generator = LearningReportGenerator(db)
    insight = await generator.generate_report(experiment_id)
    if insight is None:
        raise HTTPException(
            status_code=422,
            detail="Experiment does not meet report generation criteria "
                   "(minimum 14 days active, 30 users per variant)",
        )
    await db.commit()
    return LearningInsightResponse.model_validate(insight)


# ---------------------------------------------------------------------------
# Governance review
# ---------------------------------------------------------------------------

@router.get("/insights/pending", response_model=list[LearningInsightResponse])
async def list_pending_insights(
    db: AsyncSession = Depends(get_async_session),
):
    """List all learning insights pending governance review."""
    from app.models.experiment.learning_insight import LearningInsight
    from sqlalchemy import select

    result = await db.execute(
        select(LearningInsight).where(
            LearningInsight.review_status == "pending_review"
        ).order_by(LearningInsight.created_at.desc())
    )
    insights = result.scalars().all()
    return [LearningInsightResponse.model_validate(i) for i in insights]


@router.post("/insights/{insight_id}/review", response_model=LearningInsightResponse)
async def review_insight(
    insight_id: int,
    body: InsightReviewRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Approve or reject a learning insight (governance review)."""
    from app.models.experiment.learning_insight import LearningInsight
    from sqlalchemy import select

    result = await db.execute(
        select(LearningInsight).where(LearningInsight.id == insight_id)
    )
    insight = result.scalar_one_or_none()
    if insight is None:
        raise HTTPException(status_code=404, detail="Insight not found")
    if insight.review_status != "pending_review":
        raise HTTPException(
            status_code=422,
            detail=f"Insight already reviewed: {insight.review_status}",
        )

    insight.review_status = "approved" if body.action == "approve" else "rejected"
    insight.review_reason = body.reason
    insight.reviewed_at = datetime.now(timezone.utc)
    await db.flush()
    await db.commit()

    return LearningInsightResponse.model_validate(insight)
