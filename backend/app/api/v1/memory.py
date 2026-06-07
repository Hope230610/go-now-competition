"""Memory API endpoints — GET /user/memory/summary, timeline, footprint/places, weekly-summary."""

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.memory import MemorySummaryResponse, MemoryTimelineResponse, TimelineEntry
from app.services.memory.memory_service import get_memory_summary, get_memory_timeline

router = APIRouter()


class FootprintPlace(BaseModel):
    """A visited place for the footprint map."""
    place_name: str
    latitude: float
    longitude: float
    visit_date: str
    emotion_before: str | None = None
    satisfaction: int | None = None
    place_type: str | None = None


class FootprintPlacesResponse(BaseModel):
    """Response for footprint map places."""
    places: list[FootprintPlace] = Field(default_factory=list)
    total: int = 0


class WeeklySummaryResponse(BaseModel):
    """Weekly outing summary."""
    total_outings: int = 0
    most_visited_type: str | None = None
    avg_satisfaction: float | None = None
    mood_trend: str = Field(default="stable", description="improving | stable | declining")
    narrative: str | None = None


@router.get("/summary", response_model=MemorySummaryResponse)
async def memory_summary(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return user memory summary: last outing, days since, total outings, trajectory hint."""
    user_id = request.state.user_id
    return await get_memory_summary(db, user_id)


@router.get("/timeline", response_model=MemoryTimelineResponse)
async def memory_timeline(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
    db: AsyncSession = Depends(get_async_session),
):
    """Return user outing timeline as recovery trajectory."""
    user_id = request.state.user_id
    entries = await get_memory_timeline(db, user_id, page=page, limit=limit)
    has_more = len(entries) == limit
    return MemoryTimelineResponse(
        entries=entries,
        page=page,
        limit=limit,
        has_more=has_more,
    )


@router.get("/footprint/places", response_model=FootprintPlacesResponse)
async def footprint_places(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return all visited places (ARRIVED action sessions) for the footprint map."""
    from datetime import datetime, timezone
    from app.models.behavior.action_session import ActionSession, ActionState
    from app.models.recommendation.recommendation import Recommendation

    user_id = request.state.user_id

    # Get ARRIVED action sessions with place data
    stmt = (
        select(ActionSession)
        .where(
            ActionSession.user_id == user_id,
            ActionSession.action_state == ActionState.ARRIVED.value,
        )
        .order_by(ActionSession.arrival_confirmed_at.desc())
    )
    result = await db.execute(stmt)
    action_sessions = result.scalars().all()

    places: list[FootprintPlace] = []
    for aSession in action_sessions:
        if not aSession.latitude or not aSession.longitude:
            continue

        # Get emotion from associated session
        emotion_before = None
        satisfaction = None
        if aSession.emotion_session_id:
            rec_result = await db.execute(
                select(Recommendation)
                .where(Recommendation.session_id == aSession.emotion_session_id)
                .limit(1)
            )
            rec = rec_result.scalar_one_or_none()
            if rec:
                satisfaction = rec.satisfaction

            from app.models.emotion.emotion_analysis import EmotionAnalysis
            ea_result = await db.execute(
                select(EmotionAnalysis)
                .where(EmotionAnalysis.session_id == aSession.emotion_session_id)
                .limit(1)
            )
            ea = ea_result.scalar_one_or_none()
            if ea:
                emotion_before = ea.primary_emotion

        visit_date = (
            aSession.arrival_confirmed_at.isoformat()
            if aSession.arrival_confirmed_at
            else aSession.created_at.isoformat()
        )

        places.append(FootprintPlace(
            place_name=aSession.place_name or "未知地点",
            latitude=aSession.latitude,
            longitude=aSession.longitude,
            visit_date=visit_date,
            emotion_before=emotion_before,
            satisfaction=satisfaction,
        ))

    return FootprintPlacesResponse(places=places, total=len(places))


@router.get("/weekly-summary", response_model=WeeklySummaryResponse)
async def weekly_summary(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return weekly outing statistics and narrative."""
    from datetime import datetime, timezone, timedelta
    from app.models.recommendation.recommendation import Recommendation

    user_id = request.state.user_id
    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)

    # Get outings from last 7 days
    result = await db.execute(
        select(Recommendation)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.went_outcome == True,  # noqa: E712
            Recommendation.created_at >= seven_days_ago,
        )
        .order_by(Recommendation.created_at.desc())
    )
    outings = result.scalars().all()

    total = len(outings)
    if total == 0:
        return WeeklySummaryResponse(total_outings=0)

    # Average satisfaction
    satisfactions = [o.satisfaction for o in outings if o.satisfaction is not None]
    avg_sat = round(sum(satisfactions) / len(satisfactions), 1) if satisfactions else None

    # Most visited place type from metadata
    type_counts: dict[str, int] = {}
    for o in outings:
        if o.items and o.items[0].metadata_:
            ptype = o.items[0].metadata_.get("activity_type")
            if ptype:
                type_counts[ptype] = type_counts.get(ptype, 0) + 1
    most_visited = max(type_counts, key=type_counts.get) if type_counts else None

    # Mood trend from satisfaction sequence
    mood_trend = "stable"
    if len(satisfactions) >= 3:
        if satisfactions[0] > satisfactions[-1]:
            mood_trend = "improving"
        elif satisfactions[0] < satisfactions[-1]:
            mood_trend = "declining"

    # Narrative
    type_labels = {
        "cafe": "咖啡馆", "park": "公园", "museum": "博物馆",
        "restaurant": "餐厅", "bookstore": "书店", "walk": "散步",
    }
    type_label = type_labels.get(most_visited, most_visited) if most_visited else "出门"
    if total >= 3:
        narrative = f"这周你出门了{total}次"
        if most_visited:
            narrative += f"，去了{type_label}"
        if mood_trend == "improving":
            narrative += "，心情在慢慢变好"
        elif mood_trend == "stable":
            narrative += "，状态还不错"
    else:
        narrative = f"这周出门了{total}次，继续加油"

    return WeeklySummaryResponse(
        total_outings=total,
        most_visited_type=most_visited,
        avg_satisfaction=avg_sat,
        mood_trend=mood_trend,
        narrative=narrative,
    )
