"""Longitudinal Runtime Observatory — admin endpoints for P3.3 system health.

Provides read-only endpoints for inspecting longitudinal profiles,
governance audit trail, and system health indicators.

Governance: admin-only access. No PII exposure beyond necessary.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db import get_async_session
from app.schemas.runtime import (
    RecoveryCycleProfileRead,
    TemporalBehaviorProfileRead,
    RealityCalibrationRead,
    GovernanceAuditEntry,
)

router = APIRouter()


@router.get("/recovery-profile")
async def get_recovery_profile(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return the recovery cycle profile for the current user."""
    user_id = request.state.user_id
    from app.models.runtime.recovery_cycle_profile import RecoveryCycleProfile

    result = await db.execute(
        select(RecoveryCycleProfile)
        .where(RecoveryCycleProfile.user_id == user_id)
    )
    profile = result.scalar_one_or_none()

    if profile is None:
        return {"status": "no_profile", "message": "Insufficient sessions (need ≥3)"}

    return RecoveryCycleProfileRead(
        user_id=profile.user_id,
        recovery_velocity=profile.recovery_velocity,
        recovery_duration=profile.recovery_duration,
        relapse_interval=profile.relapse_interval,
        stabilization_window=profile.stabilization_window,
        resilience_score=profile.resilience_score,
        session_pair_count=profile.session_pair_count,
        confidence=profile.confidence,
        last_updated_at=profile.last_updated_at,
    )


@router.get("/temporal-profile")
async def get_temporal_profile(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return the temporal behavior profile for the current user."""
    user_id = request.state.user_id
    from app.models.runtime.temporal_behavior_profile import TemporalBehaviorProfile

    result = await db.execute(
        select(TemporalBehaviorProfile)
        .where(TemporalBehaviorProfile.user_id == user_id)
    )
    profile = result.scalar_one_or_none()

    if profile is None:
        return {"status": "no_profile", "message": "Insufficient sessions (need ≥10 across ≥3 days)"}

    return TemporalBehaviorProfileRead(
        user_id=profile.user_id,
        time_of_day_matrix=profile.time_of_day_matrix,
        day_of_week_matrix=profile.day_of_week_matrix,
        session_frequency=profile.session_frequency,
        active_hours=profile.active_hours.get("hours", []) if profile.active_hours else [],
        confidence=profile.confidence,
        last_updated_at=profile.last_updated_at,
    )


@router.get("/governance-audit")
async def get_governance_audit(
    request: Request,
    limit: int = 50,
    db: AsyncSession = Depends(get_async_session),
):
    """Return recent governance audit log entries for the current user."""
    user_id = request.state.user_id
    from app.models.runtime.governance_audit_log import GovernanceAuditLogEntry

    result = await db.execute(
        select(GovernanceAuditLogEntry)
        .where(GovernanceAuditLogEntry.user_id == user_id)
        .order_by(GovernanceAuditLogEntry.timestamp.desc())
        .limit(limit)
    )
    entries = list(result.scalars().all())

    return {
        "entries": [
            GovernanceAuditEntry(
                user_id=e.user_id,
                signal_key=e.signal_key,
                creation_rationale=e.creation_rationale,
                usage_context=e.usage_context,
                enforcement_point=e.enforcement_point,
                timestamp=e.timestamp,
            )
            for e in entries
        ],
        "total_count": len(entries),
    }


@router.get("/system-health")
async def get_longitudinal_system_health(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Return aggregate health metrics for the longitudinal system."""
    from app.models.runtime.recovery_cycle_profile import RecoveryCycleProfile
    from app.models.runtime.longitudinal_preference_state import LongitudinalPreferenceState
    from app.models.runtime.temporal_behavior_profile import TemporalBehaviorProfile
    from app.models.runtime.outcome_evaluation_record import OutcomeEvaluationRecord
    from app.models.runtime.reality_calibration_record import RealityCalibrationRecord
    from app.models.runtime.governance_audit_log import GovernanceAuditLogEntry

    # Aggregate counts
    recovery_count = (await db.execute(
        select(func.count()).select_from(RecoveryCycleProfile)
    )).scalar() or 0

    longitudinal_count = (await db.execute(
        select(func.count()).select_from(LongitudinalPreferenceState)
    )).scalar() or 0

    temporal_count = (await db.execute(
        select(func.count()).select_from(TemporalBehaviorProfile)
    )).scalar() or 0

    outcome_count = (await db.execute(
        select(func.count()).select_from(OutcomeEvaluationRecord)
    )).scalar() or 0

    calibration_count = (await db.execute(
        select(func.count()).select_from(RealityCalibrationRecord)
    )).scalar() or 0

    audit_count = (await db.execute(
        select(func.count()).select_from(GovernanceAuditLogEntry)
    )).scalar() or 0

    return {
        "recovery_profiles": recovery_count,
        "longitudinal_states": longitudinal_count,
        "temporal_profiles": temporal_count,
        "outcome_evaluations": outcome_count,
        "calibration_records": calibration_count,
        "audit_log_entries": audit_count,
    }
