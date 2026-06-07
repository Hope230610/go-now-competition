"""Beta Metrics API endpoint — GET /metrics/beta."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.services.metrics_service import compute_beta_metrics

router = APIRouter()


@router.get("/beta")
async def beta_metrics(
    period_days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_async_session),
):
    """Return beta funnel metrics: users, sessions, funnel stages, conversion rates."""
    return await compute_beta_metrics(db, period_days=period_days)
