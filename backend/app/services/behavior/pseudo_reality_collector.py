"""PseudoRealityCollector — app-only behavioral signal computation.

Computes six signal categories from UserBehaviorEvent, ActionSession,
and ActionOutcomeRecord data. Feeds into RRS scoring and RTI computation.

Governance: NO GPS, NO location, NO movement data. All signals derive
from app-lifecycle events, session state transitions, and self-report data.
"""

from __future__ import annotations

import statistics
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession, ActionState
from app.models.behavior.behavior_event import UserBehaviorEvent
from app.models.behavior.outcome_evaluation import ActionOutcomeRecord
from app.models.behavior.pseudo_reality_signal import PseudoRealitySignal

logger = structlog.get_logger(__name__)

_MAX_COMMITMENT_MINUTES = 60.0
_MAX_BACKGROUND_MINUTES = 120.0
_MAX_HISTORY_SESSIONS = 10
_MAX_HESITATION_PLACE_REPEAT = 5
_MAX_HESITATION_DISMISS_REPEAT = 5
_MAX_CLICK_VARIANCE = 3.0
_MAX_SHORT_LOOPS = 5
_MAX_ACTIVATION_CYCLES_PER_DAY = 2.0
_MAX_RECOVERY_DAYS = 7.0
_APP_KILL_THRESHOLD_MINUTES = 5.0
_LONG_SESSION_THRESHOLD_MINUTES = 15.0
_MEDIUM_SESSION_THRESHOLD_MINUTES = 5.0
_SHORT_SESSION_THRESHOLD_MINUTES = 2.0
_REFLECTION_TEXT_SHORT_LEN = 20
_RECENT_SESSION_DAYS = 14
_TRAJECTORY_WINDOW_DAYS = 7

_CONFIDENCE_WEIGHTS: dict[str, float] = {
    "explicit": 1.0,
    "inferred": 0.5,
    "low": 0.2,
}


# ---------------------------------------------------------------------------
# Pure computation functions
# ---------------------------------------------------------------------------


def _compute_activation_signals(
    session: ActionSession,
    events: list[UserBehaviorEvent],
) -> dict:
    navigation_start = (
        1.0 if any(e.event_type == "navigation_opened" for e in events) else 0.0
    )

    if session.place_id:
        place_selection_intent = 1.0
    elif any(e.event_type in ("visit", "click_through") for e in events):
        place_selection_intent = 0.5
    else:
        place_selection_intent = 0.0

    state = ActionState(session.action_state)
    if state in (ActionState.DEPARTED, ActionState.ARRIVED, ActionState.REFLECTED):
        if session.departure_confirmed_at and session.created_at:
            minutes = (
                session.departure_confirmed_at - session.created_at
            ).total_seconds() / 60.0
            commitment = min(1.0, max(0.0, minutes) / _MAX_COMMITMENT_MINUTES)
        else:
            commitment = 0.0
    else:
        commitment = 0.0

    signals = {
        "navigation_start": navigation_start,
        "place_selection_intent": place_selection_intent,
        "session_commitment_duration": round(commitment, 4),
    }
    composite = sum(signals.values()) / len(signals)

    return {"signals": signals, "composite": round(composite, 4)}


def _compute_abandonment_signals(
    session: ActionSession,
    events: list[UserBehaviorEvent],
    historical_sessions: list[ActionSession],
) -> dict:
    state = ActionState(session.action_state)

    has_abandoned_event = any(e.event_type == "action_abandoned" for e in events)
    has_departure_event = any(e.event_type == "departure_started" for e in events)
    route_exit_before_start = 1.0 if (has_abandoned_event and not has_departure_event) else 0.0

    navigation_cancel = (
        1.0
        if (
            state == ActionState.ABANDONED
            and session.departure_confirmed_at is None
            and session.arrival_confirmed_at is None
        )
        else 0.0
    )

    app_kill_after_route_open = 0.0
    if (
        state == ActionState.ABANDONED
        and session.navigation_opened_at
        and session.abandoned_at
    ):
        minutes_diff = (
            session.abandoned_at - session.navigation_opened_at
        ).total_seconds() / 60.0
        if 0 < minutes_diff <= _APP_KILL_THRESHOLD_MINUTES:
            app_kill_after_route_open = 1.0

    # Sessions stuck at NAVIGATING (never departed) or abandoned before departure
    recent_10 = historical_sessions[:_MAX_HISTORY_SESSIONS]
    stuck_count = sum(
        1
        for s in recent_10
        if ActionState(s.action_state) == ActionState.NAVIGATING
        or (
            ActionState(s.action_state) == ActionState.ABANDONED
            and s.departure_confirmed_at is None
        )
    )
    no_follow_through = min(1.0, stuck_count / _MAX_HISTORY_SESSIONS)

    signals = {
        "route_exit_before_start": route_exit_before_start,
        "navigation_cancel": navigation_cancel,
        "app_kill_after_route_open": app_kill_after_route_open,
        "no_follow_through_count": round(no_follow_through, 4),
    }
    composite = sum(signals.values()) / len(signals)

    return {"signals": signals, "composite": round(composite, 4)}


def _compute_reality_contact_signals(
    session: ActionSession,
    events: list[UserBehaviorEvent],
) -> dict:
    return_events = [e for e in events if e.event_type == "return_after_action"]

    bg_duration = 0.0
    if return_events and session.navigation_opened_at:
        earliest_return = min(e.created_at for e in return_events)
        minutes = max(
            0.0,
            (earliest_return - session.navigation_opened_at).total_seconds() / 60.0,
        )
        bg_duration = min(1.0, minutes / _MAX_BACKGROUND_MINUTES)

    return_latency = 0.0
    if return_events and session.navigation_opened_at:
        earliest_return = min(e.created_at for e in return_events)
        latency_minutes = max(
            0.0,
            (earliest_return - session.navigation_opened_at).total_seconds() / 60.0,
        )
        return_latency = 1.0 / (1.0 + latency_minutes / 10.0)

    state = ActionState(session.action_state)
    continuation = 0.0
    if state != ActionState.ABANDONED:
        ref_time = (
            session.arrival_confirmed_at
            or session.departure_confirmed_at
            or session.navigation_opened_at
        )
        if ref_time and session.created_at:
            duration_min = (ref_time - session.created_at).total_seconds() / 60.0
            if duration_min > _LONG_SESSION_THRESHOLD_MINUTES:
                continuation = 1.0
            elif duration_min > _MEDIUM_SESSION_THRESHOLD_MINUTES:
                continuation = 0.5

    signals = {
        "app_background_duration": round(bg_duration, 4),
        "return_latency": round(return_latency, 4),
        "session_continuation_without_abort": continuation,
    }
    composite = 0.35 * bg_duration + 0.25 * return_latency + 0.40 * continuation

    return {"signals": signals, "composite": round(composite, 4)}


def _compute_hesitation_signals(
    session: ActionSession,
    events: list[UserBehaviorEvent],
    recent_sessions: list[ActionSession],
) -> dict:
    # Repeated selection of the same place
    same_place_count = 0
    if session.place_id:
        same_place_count = sum(
            1 for s in recent_sessions if s.place_id == session.place_id
        )
    repeated_same_place = min(1.0, same_place_count / _MAX_HESITATION_PLACE_REPEAT)

    # Dismiss events sharing the same archetype
    dismiss_events = [e for e in events if e.event_type == "dismiss"]
    archetype_counts: dict[str, int] = {}
    for e in dismiss_events:
        arch = (e.event_data or {}).get("archetype")
        if arch:
            archetype_counts[arch] = archetype_counts.get(arch, 0) + 1
    max_dismiss = max(archetype_counts.values()) if archetype_counts else 0
    repeated_dismiss = min(1.0, max_dismiss / _MAX_HESITATION_DISMISS_REPEAT)

    # Variance in event-type usage across last 10 sessions
    now = datetime.now(timezone.utc)
    last_10 = recent_sessions[:10]
    type_counts_per_session: list[int] = []
    for idx, s in enumerate(last_10):
        window_end = last_10[idx + 1].created_at if idx + 1 < len(last_10) else now
        session_events = [
            e for e in events if s.created_at <= e.created_at < window_end
        ]
        type_counts_per_session.append(len(set(e.event_type for e in session_events)))

    if len(type_counts_per_session) >= 2:
        click_variance = statistics.stdev(type_counts_per_session)
    else:
        click_variance = 0.0
    high_variance = min(1.0, click_variance / _MAX_CLICK_VARIANCE)

    # Short sessions that never advanced beyond NAVIGATING
    short_loops = 0
    for s in last_10:
        s_state = ActionState(s.action_state)
        if s_state in (ActionState.NAVIGATING, ActionState.ABANDONED):
            end_time = s.abandoned_at or s.last_active_at or now
            duration = (end_time - s.created_at).total_seconds() / 60.0
            if duration < _SHORT_SESSION_THRESHOLD_MINUTES:
                short_loops += 1
    short_loop_count = min(1.0, short_loops / _MAX_SHORT_LOOPS)

    signals = {
        "repeated_same_place_selection": round(repeated_same_place, 4),
        "repeated_dismiss_of_archetype": round(repeated_dismiss, 4),
        "high_variance_in_clicks": round(high_variance, 4),
        "short_session_loop_count": round(short_loop_count, 4),
    }
    composite = sum(signals.values()) / len(signals)

    return {"signals": signals, "composite": round(composite, 4)}


def _compute_reflection_signals(
    session: ActionSession,
    outcome_record: ActionOutcomeRecord | None,
) -> dict:
    reflection_sentiment = 0.5
    emotional_delta_normalized = 0.5

    if outcome_record is not None:
        if outcome_record.reflection_score is not None:
            reflection_sentiment = outcome_record.reflection_score
        if outcome_record.emotion_delta is not None:
            emotional_delta_normalized = max(
                0.0, min(1.0, (outcome_record.emotion_delta + 1.0) / 2.0)
            )

    meta = session.metadata_ or {}
    reflection_text = meta.get("reflection_text", "")
    if len(reflection_text) > _REFLECTION_TEXT_SHORT_LEN:
        narrative_coherence = 1.0
    elif len(reflection_text) > 0:
        narrative_coherence = 0.5
    else:
        narrative_coherence = 0.0

    signals = {
        "reflection_sentiment": round(reflection_sentiment, 4),
        "emotional_delta": round(emotional_delta_normalized, 4),
        "narrative_coherence": narrative_coherence,
    }
    composite = (
        0.35 * reflection_sentiment
        + 0.45 * emotional_delta_normalized
        + 0.20 * narrative_coherence
    )

    return {"signals": signals, "composite": round(composite, 4)}


def _compute_trajectory_signals(
    session: ActionSession,
    historical_signals: list[PseudoRealitySignal],
    recent_sessions: list[ActionSession],
) -> dict:
    last_5 = recent_sessions[:5]
    if last_5:
        advanced = sum(
            1
            for s in last_5
            if ActionState(s.action_state)
            not in (ActionState.NAVIGATING, ActionState.ABANDONED)
        )
        chain_pattern = advanced / len(last_5)
    else:
        chain_pattern = 0.0

    if session.place_id and recent_sessions:
        revisit_count = sum(
            1
            for s in recent_sessions
            if s.id != session.id and s.place_id == session.place_id
        )
        comparable = max(1, len(recent_sessions) - 1)
        revisit_frequency = min(1.0, revisit_count / comparable)
    else:
        revisit_frequency = 0.0

    now = datetime.now(timezone.utc)
    cutoff_7d = now - timedelta(days=_TRAJECTORY_WINDOW_DAYS)
    recent_7d = [s for s in recent_sessions if s.created_at >= cutoff_7d]
    if recent_7d:
        active_days = len(set(s.created_at.date() for s in recent_7d))
        cycles_per_day = len(recent_7d) / max(1, active_days)
        activation_cycles = min(1.0, cycles_per_day / _MAX_ACTIVATION_CYCLES_PER_DAY)
    else:
        activation_cycles = 0.0

    sorted_sessions = sorted(recent_sessions, key=lambda s: s.created_at)
    recovery_times: list[float] = []
    for i, s in enumerate(sorted_sessions):
        if ActionState(s.action_state) == ActionState.ABANDONED and i + 1 < len(sorted_sessions):
            latency_days = (
                sorted_sessions[i + 1].created_at - s.created_at
            ).total_seconds() / 86400.0
            recovery_times.append(latency_days)

    if recovery_times:
        avg_recovery_days = sum(recovery_times) / len(recovery_times)
        recovery_latency = 1.0 - min(1.0, avg_recovery_days / _MAX_RECOVERY_DAYS)
    else:
        recovery_latency = 0.5

    signals = {
        "session_chain_pattern": round(chain_pattern, 4),
        "revisit_frequency": round(revisit_frequency, 4),
        "activation_cycles_per_day": round(activation_cycles, 4),
        "recovery_latency_trend": round(recovery_latency, 4),
    }
    composite = sum(signals.values()) / len(signals)

    return {"signals": signals, "composite": round(composite, 4)}


# ---------------------------------------------------------------------------
# Confidence weighting
# ---------------------------------------------------------------------------


def _weight_category_score(
    score: float,
    signals: dict,
    confidence_map: dict[str, str],
) -> tuple[float, float]:
    weights = [
        _CONFIDENCE_WEIGHTS.get(confidence_map.get(name, "inferred"), 0.5)
        for name in signals
    ]
    if not weights:
        return (0.0, 0.0)

    avg_confidence = sum(weights) / len(weights)
    weighted_score = score * avg_confidence

    if all(w == 0.2 for w in weights):
        weighted_score = min(weighted_score, 0.3)

    return (round(weighted_score, 4), round(avg_confidence, 4))


# ---------------------------------------------------------------------------
# Confidence maps per category
# ---------------------------------------------------------------------------

_ACTIVATION_CONF: dict[str, str] = {
    "navigation_start": "explicit",
    "place_selection_intent": "explicit",
    "session_commitment_duration": "explicit",
}

_ABANDONMENT_CONF: dict[str, str] = {
    "route_exit_before_start": "explicit",
    "navigation_cancel": "explicit",
    "app_kill_after_route_open": "explicit",
    "no_follow_through_count": "inferred",
}

_REALITY_CONTACT_CONF: dict[str, str] = {
    "app_background_duration": "inferred",
    "return_latency": "inferred",
    "session_continuation_without_abort": "explicit",
}

_HESITATION_CONF: dict[str, str] = {
    "repeated_same_place_selection": "explicit",
    "repeated_dismiss_of_archetype": "explicit",
    "high_variance_in_clicks": "inferred",
    "short_session_loop_count": "inferred",
}

_REFLECTION_CONF: dict[str, str] = {
    "reflection_sentiment": "explicit",
    "emotional_delta": "explicit",
    "narrative_coherence": "explicit",
}

_TRAJECTORY_CONF: dict[str, str] = {
    "session_chain_pattern": "inferred",
    "revisit_frequency": "inferred",
    "activation_cycles_per_day": "inferred",
    "recovery_latency_trend": "inferred",
}


# ---------------------------------------------------------------------------
# Record helpers
# ---------------------------------------------------------------------------


def _record_from_vector(vector: dict, trigger: str) -> PseudoRealitySignal:
    return PseudoRealitySignal(
        action_session_id=vector["action_session_id"],
        user_id=vector["user_id"],
        activation_signals=vector["activation"]["signals"],
        abandonment_signals=vector["abandonment"]["signals"],
        reality_contact_signals=vector["reality_contact"]["signals"],
        hesitation_signals=vector["hesitation"]["signals"],
        reflection_signals=vector["reflection"]["signals"],
        trajectory_signals=vector["trajectory"]["signals"],
        activation_score=vector["activation"]["score"],
        abandonment_penalty=vector["abandonment"]["score"],
        reality_contact_score=vector["reality_contact"]["score"],
        hesitation_score=vector["hesitation"]["score"],
        reflection_stability=vector["reflection"]["score"],
        trajectory_improvement=vector["trajectory"]["score"],
        signal_confidence=vector["overall_confidence"],
        is_degraded=vector["is_degraded"],
        collection_trigger=trigger,
    )


def _apply_vector_to_record(
    record: PseudoRealitySignal,
    vector: dict,
    trigger: str,
) -> None:
    record.activation_signals = vector["activation"]["signals"]
    record.abandonment_signals = vector["abandonment"]["signals"]
    record.reality_contact_signals = vector["reality_contact"]["signals"]
    record.hesitation_signals = vector["hesitation"]["signals"]
    record.reflection_signals = vector["reflection"]["signals"]
    record.trajectory_signals = vector["trajectory"]["signals"]
    record.activation_score = vector["activation"]["score"]
    record.abandonment_penalty = vector["abandonment"]["score"]
    record.reality_contact_score = vector["reality_contact"]["score"]
    record.hesitation_score = vector["hesitation"]["score"]
    record.reflection_stability = vector["reflection"]["score"]
    record.trajectory_improvement = vector["trajectory"]["score"]
    record.signal_confidence = vector["overall_confidence"]
    record.is_degraded = vector["is_degraded"]
    record.collection_trigger = trigger
    record.updated_at = datetime.now(timezone.utc)


def _degraded_result(action_session_id: int) -> dict:
    zero = {"score": 0.0, "confidence": 0.1, "signals": {}, "composite": 0.0}
    return {
        "action_session_id": action_session_id,
        "user_id": None,
        "activation": dict(zero),
        "abandonment": dict(zero),
        "reality_contact": dict(zero),
        "hesitation": dict(zero),
        "reflection": dict(zero),
        "trajectory": dict(zero),
        "overall_confidence": 0.1,
        "is_degraded": True,
    }


# ---------------------------------------------------------------------------
# Async orchestrator
# ---------------------------------------------------------------------------


async def compute_signal_vector(
    action_session_id: int,
    db: AsyncSession,
) -> dict:
    try:
        stmt = select(ActionSession).where(ActionSession.id == action_session_id)
        result = await db.execute(stmt)
        action_session = result.scalar_one_or_none()
        if action_session is None:
            raise ValueError(f"ActionSession {action_session_id} not found")

        user_id = action_session.user_id
        now = datetime.now(timezone.utc)
        fourteen_days_ago = now - timedelta(days=_RECENT_SESSION_DAYS)

        events_stmt = (
            select(UserBehaviorEvent)
            .where(
                UserBehaviorEvent.user_id == user_id,
                UserBehaviorEvent.created_at >= fourteen_days_ago,
            )
            .order_by(UserBehaviorEvent.created_at.asc())
        )
        events_result = await db.execute(events_stmt)
        all_recent_events = list(events_result.scalars().all())

        session_events = [
            e for e in all_recent_events if e.created_at >= action_session.created_at
        ]

        sessions_stmt = (
            select(ActionSession)
            .where(
                ActionSession.user_id == user_id,
                ActionSession.created_at >= fourteen_days_ago,
            )
            .order_by(ActionSession.created_at.desc())
        )
        sessions_result = await db.execute(sessions_stmt)
        recent_sessions = list(sessions_result.scalars().all())

        outcome_stmt = (
            select(ActionOutcomeRecord)
            .where(ActionOutcomeRecord.action_session_id == action_session_id)
            .limit(1)
        )
        outcome_result = await db.execute(outcome_stmt)
        outcome_record = outcome_result.scalar_one_or_none()

        signals_stmt = (
            select(PseudoRealitySignal)
            .where(
                PseudoRealitySignal.user_id == user_id,
                PseudoRealitySignal.created_at >= fourteen_days_ago,
            )
            .order_by(PseudoRealitySignal.created_at.desc())
        )
        signals_result = await db.execute(signals_stmt)
        historical_signals = list(signals_result.scalars().all())

        activation = _compute_activation_signals(action_session, session_events)
        abandonment = _compute_abandonment_signals(
            action_session, session_events, recent_sessions
        )
        reality_contact = _compute_reality_contact_signals(
            action_session, session_events
        )
        hesitation = _compute_hesitation_signals(
            action_session, all_recent_events, recent_sessions
        )
        reflection = _compute_reflection_signals(action_session, outcome_record)
        trajectory = _compute_trajectory_signals(
            action_session, historical_signals, recent_sessions
        )

        act_score, act_conf = _weight_category_score(
            activation["composite"], activation["signals"], _ACTIVATION_CONF
        )
        abd_score, abd_conf = _weight_category_score(
            abandonment["composite"], abandonment["signals"], _ABANDONMENT_CONF
        )
        rc_score, rc_conf = _weight_category_score(
            reality_contact["composite"],
            reality_contact["signals"],
            _REALITY_CONTACT_CONF,
        )
        hes_score, hes_conf = _weight_category_score(
            hesitation["composite"], hesitation["signals"], _HESITATION_CONF
        )
        ref_score, ref_conf = _weight_category_score(
            reflection["composite"], reflection["signals"], _REFLECTION_CONF
        )
        trj_score, trj_conf = _weight_category_score(
            trajectory["composite"], trajectory["signals"], _TRAJECTORY_CONF
        )

        overall_confidence = (act_conf + abd_conf + rc_conf + hes_conf + ref_conf + trj_conf) / 6.0

        return {
            "action_session_id": action_session_id,
            "user_id": user_id,
            "activation": {"score": act_score, "confidence": act_conf, **activation},
            "abandonment": {"score": abd_score, "confidence": abd_conf, **abandonment},
            "reality_contact": {"score": rc_score, "confidence": rc_conf, **reality_contact},
            "hesitation": {"score": hes_score, "confidence": hes_conf, **hesitation},
            "reflection": {"score": ref_score, "confidence": ref_conf, **reflection},
            "trajectory": {"score": trj_score, "confidence": trj_conf, **trajectory},
            "overall_confidence": round(overall_confidence, 4),
            "is_degraded": False,
        }

    except Exception:
        logger.exception(
            "pseudo_reality.signal_vector_error",
            action_session_id=action_session_id,
        )
        return _degraded_result(action_session_id)


# ---------------------------------------------------------------------------
# Collection entry points (called at session lifecycle boundaries)
# ---------------------------------------------------------------------------


async def collect_on_session_creation(
    session: AsyncSession,
    action_session_id: int,
) -> PseudoRealitySignal | None:
    try:
        vector = await compute_signal_vector(action_session_id, session)
        record = _record_from_vector(vector, trigger="creation")
        session.add(record)
        await session.flush()

        logger.info(
            "pseudo_reality.collection_complete",
            action_session_id=action_session_id,
            trigger="creation",
            confidence=vector["overall_confidence"],
            is_degraded=vector["is_degraded"],
        )
        return record

    except Exception:
        logger.exception(
            "pseudo_reality.collection_failed",
            action_session_id=action_session_id,
            trigger="creation",
        )
        return None


async def collect_on_transition(
    session: AsyncSession,
    action_session_id: int,
) -> PseudoRealitySignal | None:
    try:
        vector = await compute_signal_vector(action_session_id, session)

        stmt = (
            select(PseudoRealitySignal)
            .where(PseudoRealitySignal.action_session_id == action_session_id)
            .limit(1)
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing is not None:
            _apply_vector_to_record(existing, vector, trigger="transition")
            record = existing
        else:
            record = _record_from_vector(vector, trigger="transition")
            session.add(record)

        await session.flush()

        logger.info(
            "pseudo_reality.collection_complete",
            action_session_id=action_session_id,
            trigger="transition",
            confidence=vector["overall_confidence"],
            is_degraded=vector["is_degraded"],
        )
        return record

    except Exception:
        logger.exception(
            "pseudo_reality.collection_failed",
            action_session_id=action_session_id,
            trigger="transition",
        )
        return None


async def collect_on_closure(
    session: AsyncSession,
    action_session_id: int,
) -> PseudoRealitySignal | None:
    try:
        vector = await compute_signal_vector(action_session_id, session)

        stmt = (
            select(PseudoRealitySignal)
            .where(PseudoRealitySignal.action_session_id == action_session_id)
            .limit(1)
        )
        result = await session.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing is not None:
            _apply_vector_to_record(existing, vector, trigger="closure")
            record = existing
        else:
            record = _record_from_vector(vector, trigger="closure")
            session.add(record)

        await session.flush()

        logger.info(
            "pseudo_reality.collection_complete",
            action_session_id=action_session_id,
            trigger="closure",
            confidence=vector["overall_confidence"],
            is_degraded=vector["is_degraded"],
        )
        return record

    except Exception:
        logger.exception(
            "pseudo_reality.collection_failed",
            action_session_id=action_session_id,
            trigger="closure",
        )
        return None
