"""User Profile API endpoints — GET /user/profile and GET /user/encouragement."""

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.profile import UserProfileResponse
from app.services.user_profile_service import get_user_profile
from app.services.encouragement_service import get_cached_encouragement

router = APIRouter()


class EncouragementResponse(BaseModel):
    """Personalized encouragement message."""
    message: str = Field(description="Warm companion message, 15-30 chars")
    context_type: str = Field(
        description="improving | steady | gentle_push | recovery_support"
    )


@router.get("/profile", response_model=UserProfileResponse)
async def user_profile(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return unified user profile: behavior state, preferences, recovery, temporal patterns."""
    user_id = request.state.user_id
    return await get_user_profile(db, user_id)


@router.get("/encouragement", response_model=EncouragementResponse)
async def user_encouragement(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return personalized encouragement message based on user profile."""
    user_id = request.state.user_id
    message, context_type = await get_cached_encouragement(db, user_id)
    return EncouragementResponse(message=message, context_type=context_type)
