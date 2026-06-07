"""OutcomeEvaluator — tracks behavioral outcomes per action session.

Creates ActionOutcomeRecords with completion level, emotion delta,
and intervention metrics. Used by the reality calibrator.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession, ActionState
from app.models.behavior.outcome_evaluation import ActionOutcomeRecord

logger = structlog.get_logger(__name__)

# Completion level mapping
_LEVEL_NO_ACTION = 0
_LEVEL_DEPARTED = 1
_LEVEL_ARRIVED = 2
_LEVEL_REFLECTED = 3

# Confidence decay windows
_CONFIDENCE_24H = 1.0
_CONFIDENCE_48H = 0.7
_CONFIDENCE_7D = 0.4


def _action_state_to_completion_level(state: str) -> int:
    """Map action state to completion level."""
    return {
        ActionState.NAVIGATING.value: _LEVEL_NO_ACTION,
        ActionState.DEPARTED.value: _LEVEL_DEPARTED,
        ActionState.ARRIVED.value: _LEVEL_ARRIVED,
        ActionState.REFLECTED.value: _LEVEL_REFLECTED,
        ActionState.ABANDONED.value: _LEVEL_NO_ACTION,
    }.get(state, _LEVEL_NO_ACTION)


def _compute_confidence_delta(
    evaluation_time: datetime,
    follow_up_time: datetime | None,
) -> tuple[float | None, float]:
    """Compute emotion delta and confidence for an evaluation.

    Returns (delta, confidence). Returns (None, 0.0) if no follow-up session found.
    """
    if follow_up_time is None:
        return None, 0.0

    return None, 1.0  # Actual delta computed at query time with full context


async def create_outcome_record(
    action_session: ActionSession,
    db: AsyncSession,
) -> ActionOutcomeRecord | None:
    """Create or update an ActionOutcomeRecord for an action session.

    Called when the action session reaches ARRIVED, ABANDONED, or REFLECTED.
    Returns the created/updated record.
    """
    # Check if record already exists
    stmt = (
        select(ActionOutcomeRecord)
        .where(
            ActionOutcomeRecord.action_session_id == action_session.id
        )
        .limit(1)
    )
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()

    completion_level = _action_state_to_completion_level(action_session.action_state)

    # Extract reflection score from metadata if available
    reflection_score = None
    if action_session.metadata_:
        reflection_data = action_session.metadata_.get("reflection_score")
        if reflection_data is not None:
            try:
                reflection_score = float(reflection_data)
            except (ValueError, TypeError):
                pass

    if existing:
        # Update: only increase completion level (never decrease)
        if completion_level > existing.completion_level:
            existing.completion_level = completion_level
        if reflection_score is not None:
            existing.reflection_score = reflection_score
        existing.updated_at = datetime.now(timezone.utc)
        await db.flush()
        return existing

    record = ActionOutcomeRecord(
        action_session_id=action_session.id,
        user_id=action_session.user_id,
        completion_level=completion_level,
        reflection_score=reflection_score,
        intervention_count=0,
        reentry_count=0,
        confidence=_CONFIDENCE_24H,
    )
    db.add(record)
    await db.flush()

    logger.info(
        "outcome.record_created",
        action_session_id=str(action_session.public_id),
        completion_level=completion_level,
        user_id=action_session.user_id,
    )

    return record


async def compute_emotion_delta(
    action_session_id: int,
    user_id: int,
    recommendation_valence: float,
    db: AsyncSession,
) -> tuple[float | None, float]:
    """Compute emotion delta from recommendation time to next session.

    Finds the user's next EmotionSession within 48h of the action session.
    Returns (emotion_delta, confidence).
    """
    from app.models.emotion.emotion_session import EmotionSession

    # Get the action session's creation time
    stmt = (
        select(ActionSession.created_at)
        .where(ActionSession.id == action_session_id)
    )
    result = await db.execute(stmt)
    created_at = result.scalar_one_or_none()
    if created_at is None:
        return None, 0.0

    # Find next EmotionSession within 48h
    cutoff_48h = created_at + timedelta(hours=48)
    stmt = (
        select(EmotionSession)
        .where(
            EmotionSession.user_id == user_id,
            EmotionSession.created_at > created_at,
            EmotionSession.created_at <= cutoff_48h,
        )
        .order_by(EmotionSession.created_at.asc())
        .limit(1)
    )
    result = await db.execute(stmt)
    next_session = result.scalar_one_or_none()

    if next_session is None:
        return None, 0.0

    # Compute delta from next session's valence
    next_valence = getattr(next_session, "valence", None)
    if next_valence is None:
        return None, 0.0

    delta = next_valence - recommendation_valence

    # Confidence based on timing
    elapsed = next_session.created_at - created_at
    if elapsed <= timedelta(hours=24):
        confidence = _CONFIDENCE_24H
    elif elapsed <= timedelta(hours=48):
        confidence = _CONFIDENCE_48H
    else:
        confidence = _CONFIDENCE_7D

    return round(delta, 4), confidence


async def update_record_delta(
    action_session_id: int,
    delta: float | None,
    confidence: float,
    db: AsyncSession,
) -> None:
    """Update an outcome record with computed emotion delta and confidence."""
    stmt = (
        select(ActionOutcomeRecord)
        .where(
            ActionOutcomeRecord.action_session_id == action_session_id
        )
        .limit(1)
    )
    result = await db.execute(stmt)
    record = result.scalar_one_or_none()

    if record and delta is not None:
        record.emotion_delta = delta
        record.confidence = confidence
        record.updated_at = datetime.now(timezone.utc)
        await db.flush()

        logger.info(
            "outcome.delta_updated",
            action_session_id=action_session_id,
            delta=delta,
            confidence=confidence,
        )


async def get_effective_outcome_confidence(
    user_id: int,
    db: AsyncSession,
) -> float:
    """Check if sparse feedback fallback is needed.

    Returns 0.5 when <30% of sessions have emotion_delta data,
    1.0 otherwise.
    """
    total_stmt = (
        select(func.count())
        .select_from(ActionOutcomeRecord)
        .where(ActionOutcomeRecord.user_id == user_id)
    )
    delta_stmt = (
        select(func.count())
        .select_from(ActionOutcomeRecord)
        .where(
            ActionOutcomeRecord.user_id == user_id,
            ActionOutcomeRecord.emotion_delta.isnot(None),
        )
    )

    total_result = await db.execute(total_stmt)
    total = total_result.scalar() or 0

    if total == 0:
        return 1.0

    delta_result = await db.execute(delta_stmt)
    delta_count = delta_result.scalar() or 0

    ratio = delta_count / total
    if ratio < 0.3:
        return 0.5
    return 1.0


async def increment_intervention_count(
    action_session_id: int,
    db: AsyncSession,
) -> None:
    """Increment the intervention count for an action session's outcome record."""
    stmt = (
        select(ActionOutcomeRecord)
        .where(
            ActionOutcomeRecord.action_session_id == action_session_id
        )
        .limit(1)
    )
    result = await db.execute(stmt)
    record = result.scalar_one_or_none()

    if record:
        record.intervention_count += 1
        await db.flush()


async def increment_reentry_count(
    action_session_id: int,
    db: AsyncSession,
) -> None:
    """Increment the reentry count for an action session's outcome record."""
    stmt = (
        select(ActionOutcomeRecord)
        .where(
            ActionOutcomeRecord.action_session_id == action_session_id
        )
        .limit(1)
    )
    result = await db.execute(stmt)
    record = result.scalar_one_or_none()

    if record:
        record.reentry_count += 1
        await db.flush()