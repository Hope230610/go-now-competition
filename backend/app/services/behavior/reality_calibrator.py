"""RealityCalibrator — tracks comfort vs activation divergence.

Computes weekly comfort_score and activation_score per user.
Detects when the system becomes a "comfort loop" (high engagement, low activation).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession, ActionState
from app.models.behavior.outcome_evaluation import ActionOutcomeRecord
from app.models.behavior.reality_calibration import BehavioralCalibrationRecord
from app.models.behavior.reality_reconnection_score import RealityReconnectionScore

logger = structlog.get_logger(__name__)

_MIN_SESSIONS_FOR_CALIBRATION = 30
_DIVERGENCE_WEEKS_REQUIRED = 3
_ACTIVATION_BOOST_ON_DIVERGENCE = 0.1


async def compute_weekly_scores(
    user_id: int,
    week_start: date,
    db: AsyncSession,
) -> dict:
    """Compute comfort and activation scores for a weekly window.

    Returns dict with comfort_score, activation_score, calibration_window.
    """
    week_end = week_start + timedelta(days=7)

    # Count sessions in the window
    stmt = (
        select(func.count())
        .select_from(ActionSession)
        .where(
            ActionSession.user_id == user_id,
            ActionSession.created_at >= datetime.combine(week_start, datetime.min.time(), tzinfo=timezone.utc),
            ActionSession.created_at < datetime.combine(week_end, datetime.min.time(), tzinfo=timezone.utc),
        )
    )
    result = await db.execute(stmt)
    total_sessions = result.scalar() or 0

    if total_sessions < 3:
        return {
            "comfort_score": 0.0,
            "activation_score": 0.0,
            "calibration_window": total_sessions,
        }

    # Engagement signals (comfort_score)
    # Count re-entry events, reflections, and positive feedback
    reentry_stmt = (
        select(func.count())
        .select_from(ActionSession)
        .where(
            ActionSession.user_id == user_id,
            ActionSession.reconnect_required == True,
            ActionSession.created_at >= datetime.combine(week_start, datetime.min.time(), tzinfo=timezone.utc),
            ActionSession.created_at < datetime.combine(week_end, datetime.min.time(), tzinfo=timezone.utc),
        )
    )
    reentry_result = await db.execute(reentry_stmt)
    reentry_count = reentry_result.scalar() or 0

    reflection_stmt = (
        select(func.count())
        .select_from(ActionSession)
        .where(
            ActionSession.user_id == user_id,
            ActionSession.action_state == ActionState.REFLECTED.value,
            ActionSession.created_at >= datetime.combine(week_start, datetime.min.time(), tzinfo=timezone.utc),
            ActionSession.created_at < datetime.combine(week_end, datetime.min.time(), tzinfo=timezone.utc),
        )
    )
    reflection_result = await db.execute(reflection_stmt)
    reflection_count = reflection_result.scalar() or 0

    # Comfort score: re-entry rate + reflection rate
    reentry_rate = reentry_count / total_sessions if total_sessions > 0 else 0
    reflection_rate = reflection_count / total_sessions if total_sessions > 0 else 0
    comfort_score = min(1.0, (reentry_rate * 0.5) + (reflection_rate * 0.5))

    # Activation signals (activation_score)
    departed_stmt = (
        select(func.count())
        .select_from(ActionSession)
        .where(
            ActionSession.user_id == user_id,
            ActionSession.action_state.in_([
                ActionState.DEPARTED.value,
                ActionState.ARRIVED.value,
                ActionState.REFLECTED.value,
            ]),
            ActionSession.created_at >= datetime.combine(week_start, datetime.min.time(), tzinfo=timezone.utc),
            ActionSession.created_at < datetime.combine(week_end, datetime.min.time(), tzinfo=timezone.utc),
        )
    )
    departed_result = await db.execute(departed_stmt)
    departed_count = departed_result.scalar() or 0

    arrived_stmt = (
        select(func.count())
        .select_from(ActionSession)
        .where(
            ActionSession.user_id == user_id,
            ActionSession.action_state.in_([
                ActionState.ARRIVED.value,
                ActionState.REFLECTED.value,
            ]),
            ActionSession.created_at >= datetime.combine(week_start, datetime.min.time(), tzinfo=timezone.utc),
            ActionSession.created_at < datetime.combine(week_end, datetime.min.time(), tzinfo=timezone.utc),
        )
    )
    arrived_result = await db.execute(arrived_stmt)
    arrived_count = arrived_result.scalar() or 0

    # Activation score: departure rate + arrival rate
    departure_rate = departed_count / total_sessions if total_sessions > 0 else 0
    arrival_rate = arrived_count / departed_count if departed_count > 0 else 0
    activation_score = min(1.0, (departure_rate * 0.5) + (arrival_rate * 0.5))

    return {
        "comfort_score": round(comfort_score, 4),
        "activation_score": round(activation_score, 4),
        "calibration_window": total_sessions,
    }


async def _compute_weekly_avg_rrs(
    user_id: int,
    week_start: date,
    db: AsyncSession,
) -> float | None:
    """Compute average RRS for sessions in the weekly window."""
    week_end = week_start + timedelta(days=7)
    stmt = (
        select(func.avg(RealityReconnectionScore.rrs))
        .join(ActionSession, ActionSession.id == RealityReconnectionScore.action_session_id)
        .where(
            RealityReconnectionScore.user_id == user_id,
            ActionSession.created_at >= datetime.combine(week_start, datetime.min.time(), tzinfo=timezone.utc),
            ActionSession.created_at < datetime.combine(week_end, datetime.min.time(), tzinfo=timezone.utc),
            RealityReconnectionScore.rrs_confidence >= 0.3,
        )
    )
    result = await db.execute(stmt)
    avg_rrs = result.scalar()
    return round(avg_rrs, 4) if avg_rrs is not None else None


async def detect_rrs_divergence(
    user_id: int,
    current_week_start: date,
    db: AsyncSession,
) -> bool:
    """Detect RRS trend divergence: current week RRS < previous week - 0.15 while comfort rising."""
    prev_week_start = current_week_start - timedelta(days=7)

    current_avg = await _compute_weekly_avg_rrs(user_id, current_week_start, db)
    prev_avg = await _compute_weekly_avg_rrs(user_id, prev_week_start, db)

    if current_avg is None or prev_avg is None:
        return False

    rrs_declining = current_avg < (prev_avg - 0.15)

    # Check if comfort is rising (current week comfort > previous week)
    current_cal_stmt = (
        select(BehavioralCalibrationRecord.comfort_score)
        .where(
            BehavioralCalibrationRecord.user_id == user_id,
            BehavioralCalibrationRecord.week_start == current_week_start,
        )
        .limit(1)
    )
    prev_cal_stmt = (
        select(BehavioralCalibrationRecord.comfort_score)
        .where(
            BehavioralCalibrationRecord.user_id == user_id,
            BehavioralCalibrationRecord.week_start == prev_week_start,
        )
        .limit(1)
    )
    curr_result = await db.execute(current_cal_stmt)
    prev_result = await db.execute(prev_cal_stmt)
    curr_comfort = curr_result.scalar()
    prev_comfort = prev_result.scalar()

    comfort_rising = (
        curr_comfort is not None
        and prev_comfort is not None
        and curr_comfort > prev_comfort
    )

    if rrs_declining and comfort_rising:
        logger.info(
            "reality_cal.rrs_divergence_detected",
            user_id=user_id,
            current_rrs=current_avg,
            prev_rrs=prev_avg,
            comfort_rising=True,
        )
        return True

    return False


async def detect_divergence(
    user_id: int,
    db: AsyncSession,
) -> bool:
    """Check if comfort↑ + activation↓ trend exists for 3+ consecutive weeks.

    Returns True if comfort_loop_risk should be flagged.
    """
    stmt = (
        select(BehavioralCalibrationRecord)
        .where(
            BehavioralCalibrationRecord.user_id == user_id,
        )
        .order_by(BehavioralCalibrationRecord.week_start.desc())
        .limit(_DIVERGENCE_WEEKS_REQUIRED + 1)
    )
    result = await db.execute(stmt)
    records = result.scalars().all()

    if len(records) < _DIVERGENCE_WEEKS_REQUIRED:
        return False

    # Check if comfort is rising AND activation is falling for N consecutive weeks
    comfort_rising = True
    activation_falling = True

    # Compare each week to the previous
    for i in range(len(records) - 1):
        curr = records[i]
        prev = records[i + 1]

        if curr.comfort_score <= prev.comfort_score:
            comfort_rising = False
            break

        if curr.activation_score >= prev.activation_score:
            activation_falling = False
            break

    divergence = comfort_rising and activation_falling
    if divergence:
        logger.info(
            "reality_cal.divergence_detected",
            user_id=user_id,
            weeks=len(records),
            comfort_trend=[round(r.comfort_score, 3) for r in records],
            activation_trend=[round(r.activation_score, 3) for r in records],
        )

    return divergence


def should_apply_activation_boost(divergence_detected: bool) -> float:
    """Return the action_weight boost (0.0 or 0.1) when divergence is detected."""
    return _ACTIVATION_BOOST_ON_DIVERGENCE if divergence_detected else 0.0


async def get_or_create_weekly_record(
    user_id: int,
    week_start: date,
    db: AsyncSession,
) -> BehavioralCalibrationRecord:
    """Get existing record or create a new one for the given week."""
    stmt = (
        select(BehavioralCalibrationRecord)
        .where(
            BehavioralCalibrationRecord.user_id == user_id,
            BehavioralCalibrationRecord.week_start == week_start,
        )
        .limit(1)
    )
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing:
        return existing

    record = BehavioralCalibrationRecord(
        user_id=user_id,
        week_start=week_start,
        comfort_score=0.0,
        activation_score=0.0,
        divergence_detected=False,
        calibration_window=0,
    )
    db.add(record)
    await db.flush()
    return record


async def run_weekly_calibration(
    user_id: int,
    db: AsyncSession,
) -> dict:
    """Run weekly calibration for a user.

    Returns the calibration result with scores and divergence status.
    """
    # Get current week start (Monday)
    today = datetime.now(timezone.utc).date()
    week_start = today - timedelta(days=today.weekday())

    # Check minimum session threshold
    stmt = (
        select(func.count())
        .select_from(ActionSession)
        .where(
            ActionSession.user_id == user_id,
            ActionSession.action_state.in_([
                ActionState.ARRIVED.value,
                ActionState.REFLECTED.value,
            ]),
        )
    )
    result = await db.execute(stmt)
    completed_count = result.scalar() or 0

    if completed_count < _MIN_SESSIONS_FOR_CALIBRATION:
        return {
            "status": "insufficient_data",
            "completed_sessions": completed_count,
            "required": _MIN_SESSIONS_FOR_CALIBRATION,
        }

    # Compute scores
    scores = await compute_weekly_scores(user_id, week_start, db)

    # Get or create record
    record = await get_or_create_weekly_record(user_id, week_start, db)
    record.comfort_score = scores["comfort_score"]
    record.activation_score = scores["activation_score"]
    record.calibration_window = scores["calibration_window"]

    # RRS enrichment: compute avg_rrs for the week
    avg_rrs = await _compute_weekly_avg_rrs(user_id, week_start, db)
    metadata = record.metadata_ or {}
    if avg_rrs is not None:
        metadata["avg_rrs"] = avg_rrs
    record.metadata_ = metadata

    # Detect divergence (both classic and RRS-trend based)
    divergence = await detect_divergence(user_id, db)
    rrs_divergence = await detect_rrs_divergence(user_id, week_start, db)
    record.divergence_detected = divergence or rrs_divergence
    record.updated_at = datetime.now(timezone.utc)

    await db.flush()

    logger.info(
        "reality_cal.weekly_complete",
        user_id=user_id,
        week_start=week_start.isoformat(),
        comfort=record.comfort_score,
        activation=record.activation_score,
        divergence=divergence,
    )

    return {
        "status": "calibrated",
        "comfort_score": record.comfort_score,
        "activation_score": record.activation_score,
        "divergence_detected": divergence,
        "calibration_window": record.calibration_window,
    }