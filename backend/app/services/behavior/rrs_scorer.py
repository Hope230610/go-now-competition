"""RRS Scorer — computes Reality Reconnection Score and Reality Tolerance Index.

RRS is a composite metric that measures how effectively a user is reconnecting
with physical reality through the app. It weights five behavioral signal
categories and adapts based on the user's Reality Tolerance Index (RTI).

RTI is a longitudinal metric measuring whether the user's engagement pattern
reflects genuine behavioral recovery vs. pseudo-reality dependency.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.pseudo_reality_signal import PseudoRealitySignal
from app.models.behavior.reality_reconnection_score import RealityReconnectionScore

logger = structlog.get_logger(__name__)

_DEFAULT_WEIGHTS: dict[str, float] = {
    "activation": 0.25,
    "reality_contact": 0.20,
    "abandonment": 0.20,
    "reflection": 0.20,
    "trajectory": 0.15,
}

_LOW_RTI_WEIGHTS: dict[str, float] = {
    "activation": 0.25,
    "reality_contact": 0.10,
    "abandonment": 0.20,
    "reflection": 0.30,
    "trajectory": 0.15,
}

_ACTIVE_SESSION_WEIGHTS: dict[str, float] = {
    "activation": 0.36,
    "abandonment": 0.29,
    "trajectory": 0.22,
}

_NEUTRAL_TRAJECTORY = 0.5
_DEGRADED_RRS = 0.0
_DEGRADED_CONFIDENCE = 0.1
_RTI_MIN_RECORDS = 2
_RTI_NEUTRAL_PRIOR = 0.5


def _compute_rrs_weights(rti: float | None) -> dict[str, float]:
    """Return weight distribution for RRS computation based on RTI.

    When RTI < 0.3 (high pseudo-reality dependency), shift weight away from
    reality_contact and toward reflection — the user needs more internal
    processing support before external reality contact becomes meaningful.
    """
    if rti is not None and rti < 0.3:
        return dict(_LOW_RTI_WEIGHTS)
    return dict(_DEFAULT_WEIGHTS)


def compute_rrs(
    signal_vector: dict[str, Any],
    rti: float | None = None,
) -> dict[str, Any]:
    """Compute Reality Reconnection Score from a signal vector.

    Pure function — no side effects. Handles degraded signals, missing
    categories, and weight redistribution for active sessions.

    Args:
        signal_vector: Keys matching PseudoRealitySignal composite scores
            plus signal_confidence and is_degraded.
        rti: Optional Reality Tolerance Index for weight adjustment.
    """
    if signal_vector.get("is_degraded", False):
        return {
            "rrs": _DEGRADED_RRS,
            "confidence": _DEGRADED_CONFIDENCE,
            "component_scores": {},
            "signal_count": 0,
            "weights_used": {},
        }

    weights = _compute_rrs_weights(rti)

    activation = signal_vector.get("activation_score")
    reality_contact = signal_vector.get("reality_contact_score")
    abandonment = signal_vector.get("abandonment_penalty")
    reflection = signal_vector.get("reflection_stability")
    trajectory = signal_vector.get("trajectory_improvement")
    signal_confidence = signal_vector.get("signal_confidence", 0.0)

    # Missing reality_contact + reflection → active session renormalization
    if reality_contact is None and reflection is None:
        weights = dict(_ACTIVE_SESSION_WEIGHTS)

    # Missing trajectory → neutral prior, keep original weights
    if trajectory is None:
        trajectory = _NEUTRAL_TRAJECTORY

    component_scores: dict[str, float] = {}
    weighted_sum = 0.0
    total_weight = 0.0

    score_map: dict[str, float | None] = {
        "activation": activation,
        "reality_contact": reality_contact,
        "abandonment": None if abandonment is None else (1.0 - abandonment),
        "reflection": reflection,
        "trajectory": trajectory,
    }

    for category, weight in weights.items():
        raw_value = score_map.get(category)
        if raw_value is None:
            continue
        clamped = max(0.0, min(1.0, raw_value))
        component_scores[category] = round(clamped, 4)
        weighted_sum += weight * clamped
        total_weight += weight

    if total_weight > 0:
        rrs = weighted_sum / total_weight
    else:
        rrs = 0.0

    rrs = round(max(0.0, min(1.0, rrs)), 4)

    # Confidence: average of non-None category confidences
    confidence_factors = [signal_confidence]
    for category in ("activation", "abandonment", "reality_contact", "reflection", "trajectory"):
        if score_map[category] is not None:
            confidence_factors.append(signal_confidence)
    confidence = round(sum(confidence_factors) / len(confidence_factors), 4) if confidence_factors else 0.0

    signal_count = len(component_scores)

    logger.debug(
        "rrs.computed",
        rrs=rrs,
        confidence=confidence,
        signal_count=signal_count,
        categories=list(component_scores.keys()),
    )

    return {
        "rrs": rrs,
        "confidence": confidence,
        "component_scores": component_scores,
        "signal_count": signal_count,
        "weights_used": {k: round(v, 4) for k, v in weights.items()},
    }


async def compute_rti(
    user_id: int,
    db: AsyncSession,
    lookback_days: int = 14,
) -> float:
    """Compute Reality Tolerance Index for a user.

    RTI measures whether the user's engagement pattern reflects genuine
    behavioral recovery or pseudo-reality dependency. Lower RTI means
    higher dependency risk — the user repeatedly returns to the app
    without sustained reality engagement.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)

    stmt = (
        select(PseudoRealitySignal)
        .where(
            PseudoRealitySignal.user_id == user_id,
            PseudoRealitySignal.created_at >= cutoff,
        )
        .order_by(PseudoRealitySignal.created_at.desc())
    )
    result = await db.execute(stmt)
    records = list(result.scalars().all())

    if len(records) < _RTI_MIN_RECORDS:
        logger.debug("rti.insufficient_data", user_id=user_id, record_count=len(records))
        return _RTI_NEUTRAL_PRIOR

    # Dwell stability: average reality_contact_score across records
    contact_scores = [
        r.reality_contact_score
        for r in records
        if r.reality_contact_score is not None
    ]
    dwell_stability = (
        sum(contact_scores) / len(contact_scores) if contact_scores else 0.5
    )

    # Rapid return frequency: records where return_latency > 0.7
    rapid_return_count = 0
    for r in records:
        if r.reality_contact_signals and isinstance(r.reality_contact_signals, dict):
            return_latency = r.reality_contact_signals.get("return_latency", 0.5)
            if return_latency > 0.7:
                rapid_return_count += 1
    rapid_return_frequency = rapid_return_count / len(records) if records else 0.0

    # Emotional collapse signals: records where reflection_stability < 0.2
    collapse_count = 0
    for r in records:
        if r.reflection_stability is not None and r.reflection_stability < 0.2:
            collapse_count += 1
    emotional_collapse_signals = collapse_count / len(records) if records else 0.0

    rti_value = max(
        0.0,
        min(1.0, dwell_stability - rapid_return_frequency - emotional_collapse_signals),
    )
    rti_value = round(rti_value, 4)

    logger.info(
        "rti.computed",
        user_id=user_id,
        rti=rti_value,
        dwell_stability=round(dwell_stability, 4),
        rapid_return_frequency=round(rapid_return_frequency, 4),
        emotional_collapse_signals=round(emotional_collapse_signals, 4),
        record_count=len(records),
    )

    return rti_value


async def persist_rrs(
    action_session_id: int,
    user_id: int,
    rrs_result: dict[str, Any],
    db: AsyncSession,
) -> RealityReconnectionScore | None:
    """Persist an RRS result to the database.

    Creates or updates the RealityReconnectionScore record for the given
    action session. Returns None only on unexpected flush failure.
    """
    stmt = (
        select(RealityReconnectionScore)
        .where(RealityReconnectionScore.action_session_id == action_session_id)
        .limit(1)
    )
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing is not None:
        existing.rrs = rrs_result["rrs"]
        existing.rrs_confidence = rrs_result["confidence"]
        existing.component_scores = rrs_result["component_scores"]
        existing.signal_count = rrs_result["signal_count"]
        existing.weights_used = rrs_result["weights_used"]
        record = existing
        logger.debug("rrs.updated", action_session_id=action_session_id, rrs=rrs_result["rrs"])
    else:
        record = RealityReconnectionScore(
            action_session_id=action_session_id,
            user_id=user_id,
            rrs=rrs_result["rrs"],
            rrs_confidence=rrs_result["confidence"],
            component_scores=rrs_result["component_scores"],
            signal_count=rrs_result["signal_count"],
            weights_used=rrs_result["weights_used"],
        )
        db.add(record)
        logger.debug("rrs.created", action_session_id=action_session_id, rrs=rrs_result["rrs"])

    await db.flush()
    return record
