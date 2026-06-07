"""Memory service — aggregates user recovery data into summary and timeline.

No new tables. Reads from Recommendation, EmotionAnalysis, and UserBehaviorState.
No LLM calls. Pure DB reads + arithmetic + rule-based narrative.
"""

from __future__ import annotations

from datetime import datetime, timezone

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.behavior_state import BehaviorStateRepository
from app.repositories.recommendation import RecommendationRepository
from app.schemas.memory import LastOutingContext, MemorySummaryResponse, TimelineEntry

logger = structlog.get_logger(__name__)


async def _get_visited_session_ids(
    db: AsyncSession, user_id: int
) -> set[int]:
    """Get emotion_session_ids that have confirmed ARRIVED action sessions."""
    from sqlalchemy import select
    from app.models.behavior.action_session import ActionSession, ActionState

    result = await db.execute(
        select(ActionSession.emotion_session_id)
        .where(
            ActionSession.user_id == user_id,
            ActionSession.action_state == ActionState.ARRIVED.value,
            ActionSession.emotion_session_id.isnot(None),
        )
    )
    return {row[0] for row in result.all()}

# Trajectory hint thresholds (from design.md D2)
_MOMENTUM_IMPROVING_THRESHOLD = 0.3
_MOMENTUM_STRUGGLING_THRESHOLD = -0.3


def _derive_trajectory_hint(momentum: float) -> str:
    """Map continuous momentum to discrete hint. Rule-based, no LLM."""
    if momentum > _MOMENTUM_IMPROVING_THRESHOLD:
        return "improving"
    elif momentum < _MOMENTUM_STRUGGLING_THRESHOLD:
        return "struggling"
    return "stable"


def _compute_streak(outings: list) -> int:
    """Count consecutive outings from most recent, grouping by date.

    A 'streak' means the user went out on consecutive days (not consecutive sessions).
    """
    if not outings:
        return 0

    dates_seen: list[datetime] = []
    for rec in outings:
        if rec.feedback_at:
            day = rec.feedback_at.replace(hour=0, minute=0, second=0, microsecond=0)
            if not dates_seen or day != dates_seen[-1]:
                dates_seen.append(day)

    if not dates_seen:
        return 0

    streak = 1
    for i in range(1, len(dates_seen)):
        gap = (dates_seen[i - 1] - dates_seen[i]).days
        if gap == 1:
            streak += 1
        else:
            break

    return streak


def _extract_location_from_metadata(metadata: dict | None) -> str | None:
    """Extract location_name from RecommendationItem.metadata_ JSONB."""
    if not metadata:
        return None
    return metadata.get("location_name")


def _extract_activity_from_metadata(metadata: dict | None) -> str | None:
    """Extract activity_type from RecommendationItem.metadata_ JSONB."""
    if not metadata:
        return None
    return metadata.get("activity_type")


async def get_memory_summary(
    db: AsyncSession,
    user_id: int,
) -> MemorySummaryResponse:
    """Build user memory summary from existing data.

    Reads: Recommendation (outings), UserBehaviorState (momentum).
    No LLM. Pure aggregation.
    """
    rec_repo = RecommendationRepository(db)
    state_repo = BehaviorStateRepository(db)

    # Fetch last outing
    outings = await rec_repo.get_completed_outings(user_id, limit=50)
    total_outings = len(outings)
    last_rec = outings[0] if outings else None

    # Build last outing context
    last_outing = None
    days_since_outing = None
    if last_rec and last_rec.feedback_at:
        now = datetime.now(timezone.utc)
        delta = now - last_rec.feedback_at
        days_since_outing = delta.days

        # Extract location from first item's metadata
        location = None
        activity = None
        if last_rec.items:
            first_item_meta = last_rec.items[0].metadata_ if last_rec.items[0].metadata_ else {}
            location = _extract_location_from_metadata(first_item_meta)
            activity = _extract_activity_from_metadata(first_item_meta)

        last_outing = LastOutingContext(
            date=last_rec.feedback_at.isoformat(),
            location=location,
            activity=activity,
            satisfaction=last_rec.satisfaction,
            mood_after=last_rec.mood_after,
        )

    # Compute streak
    streak = _compute_streak(outings)

    # Get trajectory hint from behavior state
    behavior_state = await state_repo.get_by_user_id(user_id)
    momentum = behavior_state.momentum if behavior_state else 0.0
    trajectory_hint = _derive_trajectory_hint(momentum)

    return MemorySummaryResponse(
        last_outing=last_outing,
        days_since_outing=days_since_outing,
        total_outings=total_outings,
        streak=streak,
        trajectory_hint=trajectory_hint,
    )


async def get_memory_timeline(
    db: AsyncSession,
    user_id: int,
    page: int = 1,
    limit: int = 20,
) -> list[TimelineEntry]:
    """Build outing timeline for recovery trajectory display.

    Returns completed outings with emotion_before from EmotionAnalysis.
    Sorted by feedback_at DESC (most recent first).
    """
    rec_repo = RecommendationRepository(db)
    offset = (page - 1) * limit
    outings = await rec_repo.get_completed_outings(user_id, limit=limit, offset=offset)

    # Check which sessions have confirmed arrivals
    visited_ids = await _get_visited_session_ids(db, user_id)

    entries: list[TimelineEntry] = []
    for rec in outings:
        # Extract location from first item's metadata
        location = None
        if rec.items:
            first_item_meta = rec.items[0].metadata_ if rec.items[0].metadata_ else {}
            location = _extract_location_from_metadata(first_item_meta)

        # Get emotion_before from EmotionAnalysis via session relationship
        emotion_before = None
        if rec.session and hasattr(rec.session, "emotion_analysis") and rec.session.emotion_analysis:
            emotion_before = rec.session.emotion_analysis.primary_emotion

        entries.append(
            TimelineEntry(
                date=rec.feedback_at.isoformat() if rec.feedback_at else rec.created_at.isoformat(),
                location=location,
                emotion_before=emotion_before,
                satisfaction=rec.satisfaction,
                mood_after=rec.mood_after,
                visit_status="visited" if rec.session_id in visited_ids else "analyzed",
            )
        )

    return entries
