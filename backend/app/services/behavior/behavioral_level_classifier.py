"""BehavioralLevelClassifier — classifies action sessions into recovery levels.

Six-tier behavioral recovery taxonomy (0=frozen through 5=recovered).
Used to track user progression from disengagement back to active reality contact.

Level semantics:
  0 FROZEN — no sessions in 14d or all abandoned without progress
  1 COGNITIVE_RELEASE — app interaction present but no action session
  2 ACTION_TRIGGERED — session created but stalled or abandoned at NAVIGATING
  3 REALITY_EXPOSURE — session advanced to DEPARTED/ARRIVED, or RRS signals present
  4 STABLE_CONTACT — sustained level-3+ across sessions with stable RRS
  5 RECOVERED — sustained level-4+ across 7+ days with positive emotion trend
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession, ActionState
from app.models.behavior.behavior_event import UserBehaviorEvent
from app.models.behavior.outcome_evaluation import ActionOutcomeRecord
from app.models.behavior.pseudo_reality_signal import PseudoRealitySignal
from app.models.behavior.reality_reconnection_score import RealityReconnectionScore

logger = structlog.get_logger(__name__)

LEVEL_FROZEN = 0
LEVEL_COGNITIVE_RELEASE = 1
LEVEL_ACTION_TRIGGERED = 2
LEVEL_REALITY_EXPOSURE = 3
LEVEL_STABLE_CONTACT = 4
LEVEL_RECOVERED = 5

_ACTION_INTERACTION_TYPES = {"visit", "click_through", "dwell"}
_ADVANCED_STATES = {ActionState.DEPARTED.value, ActionState.ARRIVED.value, ActionState.REFLECTED.value}


def _detect_level_zero(
    session: ActionSession,
    recent_sessions: list[ActionSession],
) -> bool:
    """Frozen: no sessions in 14 days, or every session abandoned without progress."""
    if not recent_sessions:
        return True

    return all(
        s.action_state == ActionState.ABANDONED.value
        and s.action_state not in _ADVANCED_STATES
        for s in recent_sessions
    )


def _detect_level_one(
    user_id: int,
    recent_events: list[UserBehaviorEvent],
) -> bool:
    """Cognitive release: app interaction present but no action session in 7 days."""
    has_interaction = any(
        ev.event_type in _ACTION_INTERACTION_TYPES for ev in recent_events
    )
    return has_interaction


def _detect_level_two(
    session: ActionSession,
) -> bool:
    """Action triggered: session stalled at NAVIGATING >30 min or abandoned without progress."""
    now = datetime.now(timezone.utc)

    if (
        session.action_state == ActionState.NAVIGATING.value
        and session.created_at is not None
        and (now - session.created_at) > timedelta(minutes=30)
    ):
        return True

    if (
        session.action_state == ActionState.ABANDONED.value
        and session.action_state not in _ADVANCED_STATES
    ):
        return True

    return False


def _detect_level_three(
    session: ActionSession,
    rrs: float | None,
    reality_contact: float | None,
) -> bool:
    """Reality exposure: advanced beyond NAVIGATING, or RRS/reality_contact signals present."""
    if session.action_state in _ADVANCED_STATES:
        return True

    if rrs is not None and rrs >= 0.4 and reality_contact is not None and reality_contact > 0.0:
        return True

    return False


def _detect_level_four(
    recent_levels: list[int],
    recent_rrs_values: list[float],
    dwell_stability: float,
) -> bool:
    """Stable contact: sustained level-3+ across 2+ consecutive sessions with stable signals."""
    if len(recent_levels) < 2:
        return False

    # last 2+ consecutive levels must all be >= 3
    consecutive = 0
    for level in reversed(recent_levels):
        if level >= 3:
            consecutive += 1
        else:
            break

    if consecutive < 2:
        return False

    if not recent_rrs_values:
        return False

    most_recent_rrs = recent_rrs_values[-1]
    return most_recent_rrs >= 0.5 and dwell_stability >= 0.5


def _detect_level_five(
    recent_levels: list[int],
    recent_rrs_values: list[float],
    recent_emotion_deltas: list[float | None],
    recent_timestamps: list[datetime],
) -> bool:
    """Recovered: sustained level-4+ across 3+ sessions spanning 7+ days with positive emotion trend."""
    if len(recent_levels) < 3:
        return False

    # last 3+ consecutive levels must all be >= 4
    consecutive = 0
    for level in reversed(recent_levels):
        if level >= 4:
            consecutive += 1
        else:
            break

    if consecutive < 3:
        return False

    # chain must span >= 7 days
    if len(recent_timestamps) >= 3:
        chain_start = recent_timestamps[-consecutive]
        chain_end = recent_timestamps[-1]
        if (chain_end - chain_start) < timedelta(days=7):
            return False
    else:
        return False

    # emotional_delta trend must be positive: last delta > first delta in the chain
    chain_deltas = recent_emotion_deltas[-consecutive:]
    non_none_deltas = [d for d in chain_deltas if d is not None]
    if len(non_none_deltas) < 2:
        return False

    return non_none_deltas[-1] > non_none_deltas[0]


async def classify_level(
    user_id: int,
    action_session_id: int,
    rrs: float | None,
    db: AsyncSession,
) -> int:
    """Classify the behavioral recovery level for an action session.

    Checks levels from 5 (recovered) down to 0 (frozen); highest match wins.
    Applies hysteresis: upgrades require 2 consecutive sessions at target level.
    """
    now = datetime.now(timezone.utc)

    # Load current session
    session_stmt = select(ActionSession).where(ActionSession.id == action_session_id)
    session_result = await db.execute(session_stmt)
    current_session = session_result.scalar_one()

    # Recent sessions (last 14 days)
    fourteen_days_ago = now - timedelta(days=14)
    recent_sessions_stmt = (
        select(ActionSession)
        .where(
            ActionSession.user_id == user_id,
            ActionSession.created_at >= fourteen_days_ago,
        )
        .order_by(ActionSession.created_at.desc())
    )
    recent_sessions_result = await db.execute(recent_sessions_stmt)
    recent_sessions = list(recent_sessions_result.scalars().all())

    # Recent events (last 7 days)
    seven_days_ago = now - timedelta(days=7)
    events_stmt = (
        select(UserBehaviorEvent)
        .where(
            UserBehaviorEvent.user_id == user_id,
            UserBehaviorEvent.created_at >= seven_days_ago,
        )
        .order_by(UserBehaviorEvent.created_at.desc())
    )
    events_result = await db.execute(events_stmt)
    recent_events = list(events_result.scalars().all())

    # Has session in last 7 days
    has_recent_session = any(
        s.created_at >= seven_days_ago for s in recent_sessions
    )

    # Recent outcome records (last 10)
    outcomes_stmt = (
        select(ActionOutcomeRecord)
        .where(ActionOutcomeRecord.user_id == user_id)
        .order_by(ActionOutcomeRecord.evaluation_time.desc())
        .limit(10)
    )
    outcomes_result = await db.execute(outcomes_stmt)
    recent_outcomes = list(outcomes_result.scalars().all())

    recent_levels = [o.behavioral_level for o in recent_outcomes if o.behavioral_level is not None]
    recent_rrs_values_stmt = (
        select(RealityReconnectionScore.rrs)
        .where(RealityReconnectionScore.user_id == user_id)
        .order_by(RealityReconnectionScore.created_at.desc())
        .limit(10)
    )
    recent_rrs_result = await db.execute(recent_rrs_values_stmt)
    recent_rrs_values = [row[0] for row in recent_rrs_result.all()]

    recent_emotion_deltas = [o.emotion_delta for o in recent_outcomes]
    recent_timestamps = [
        o.evaluation_time for o in recent_outcomes
        if o.evaluation_time is not None
    ]

    # PseudoRealitySignal for current session
    prs_stmt = (
        select(PseudoRealitySignal)
        .where(PseudoRealitySignal.action_session_id == action_session_id)
        .limit(1)
    )
    prs_result = await db.execute(prs_stmt)
    prs = prs_result.scalar_one_or_none()

    reality_contact = prs.reality_contact_score if prs else None

    # RealityReconnectionScore for current session
    rrs_stmt = (
        select(RealityReconnectionScore)
        .where(RealityReconnectionScore.action_session_id == action_session_id)
        .limit(1)
    )
    rrs_result = await db.execute(rrs_stmt)
    rrs_record = rrs_result.scalar_one_or_none()
    session_rrs = rrs_record.rrs if rrs_record else rrs

    # Dwell stability from PseudoRealitySignal reflection_stability as proxy
    dwell_stability = prs.reflection_stability if prs and prs.reflection_stability is not None else 0.0

    # Check levels from highest to lowest
    computed_level = LEVEL_FROZEN

    if _detect_level_five(recent_levels, recent_rrs_values, recent_emotion_deltas, recent_timestamps):
        computed_level = LEVEL_RECOVERED
    elif _detect_level_four(recent_levels, recent_rrs_values, dwell_stability):
        computed_level = LEVEL_STABLE_CONTACT
    elif _detect_level_three(current_session, session_rrs, reality_contact):
        computed_level = LEVEL_REALITY_EXPOSURE
    elif _detect_level_two(current_session):
        computed_level = LEVEL_ACTION_TRIGGERED
    elif not has_recent_session and _detect_level_one(user_id, recent_events):
        computed_level = LEVEL_COGNITIVE_RELEASE
    elif _detect_level_zero(current_session, recent_sessions):
        computed_level = LEVEL_FROZEN

    # Hysteresis: upgrade requires 2 consecutive sessions at target level
    previous_level = None
    previous_previous_level = None
    if recent_outcomes:
        latest = recent_outcomes[0]
        previous_level = latest.behavioral_level
        if len(recent_outcomes) >= 2:
            previous_previous_level = recent_outcomes[1].behavioral_level

    if previous_level is not None and computed_level > previous_level:
        if previous_previous_level != computed_level:
            computed_level = previous_level

    logger.info(
        "blc.level_classified",
        user_id=user_id,
        action_session_id=action_session_id,
        computed_level=computed_level,
        previous_level=previous_level,
        session_state=current_session.action_state,
        session_rrs=session_rrs,
        reality_contact=reality_contact,
    )

    return computed_level


async def persist_level(
    action_session_id: int,
    level: int,
    db: AsyncSession,
) -> None:
    """Update ActionOutcomeRecord.behavioral_level for the given session."""
    stmt = (
        select(ActionOutcomeRecord)
        .where(ActionOutcomeRecord.action_session_id == action_session_id)
        .limit(1)
    )
    result = await db.execute(stmt)
    record = result.scalar_one_or_none()

    if record is None:
        logger.warning(
            "blc.persist_no_record",
            action_session_id=action_session_id,
            level=level,
        )
        return

    record.behavioral_level = level
    record.updated_at = datetime.now(timezone.utc)
    await db.flush()

    logger.info(
        "blc.level_persisted",
        action_session_id=action_session_id,
        level=level,
        user_id=record.user_id,
    )
