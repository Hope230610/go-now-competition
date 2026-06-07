"""Session API endpoints — POST /sessions/analyze."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.session import AnalyzeRequest, AnalyzeResponse
from app.services.session import process_analyze_request
from app.core.exceptions import GoNowException, ValidationError

router = APIRouter()

MAX_TEXT_LENGTH = 10000


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze(
    body: AnalyzeRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Analyze user emotion input and return structured recommendation.

    Full pipeline: emotion input → AI analysis → scenario reasoning
    → recommendation generation → motivation message → DB persistence
    → structured JSON response.
    """
    if len(body.text) > MAX_TEXT_LENGTH:
        raise ValidationError(f"Text exceeds maximum length of {MAX_TEXT_LENGTH} characters")

    user_id = request.state.user_id
    device_id = getattr(request.state, "device_id", "")
    request_id = getattr(request.state, "request_id", None)

    result = await process_analyze_request(
        db,
        user_id=user_id,
        device_id=device_id,
        text=body.text,
        user_lat=body.user_lat,
        user_lng=body.user_lng,
        user_city=body.user_city,
        request_id=request_id,
    )
    return result
