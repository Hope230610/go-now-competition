"""Preferences API endpoints — preference signal querying and management."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.preferences import PreferenceProfile
from app.services.preferences.extraction_service import PreferenceExtractionService

router = APIRouter()


@router.get("/users/{user_id}/preferences", response_model=PreferenceProfile)
async def get_user_preferences(
    user_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    """Get the current preference profile for a user.

    Returns active preference signals with decay applied.
    Signals below the minimum confidence threshold (0.1) are excluded.
    """
    service = PreferenceExtractionService(db)
    profile = await service.get_profile(user_id)
    return profile


@router.delete("/users/{user_id}/preferences")
async def delete_user_preferences(
    user_id: int,
    db: AsyncSession = Depends(get_async_session),
):
    """Delete all preference signals for a user.

    Reverts the user to cold-start behavior (fixed scoring weights).
    """
    service = PreferenceExtractionService(db)
    count = await service.delete_all_signals(user_id)
    return {"deleted": count, "acknowledged": True}
