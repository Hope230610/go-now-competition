"""User Profile Service — aggregates behavior, preference, recovery, and temporal data."""

from __future__ import annotations

import asyncio

import structlog
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.user_behavior_state import UserBehaviorState
from app.models.emotion.emotion_session import EmotionSession
from app.models.preferences.preference_signal import PreferenceSignal
from app.models.runtime.recovery_cycle_profile import RecoveryCycleProfile
from app.models.runtime.temporal_behavior_profile import TemporalBehaviorProfile
from app.schemas.profile import (
    BehaviorStateSummary,
    MotivationalContext,
    PreferenceSummary,
    RecoverySummary,
    SummaryStats,
    TemporalSummary,
    UserProfileResponse,
)

logger = structlog.get_logger(__name__)

# Map time slot keys to user-friendly labels
_TIME_SLOT_LABELS = {
    "early_morning": "清晨",
    "morning": "上午",
    "afternoon": "下午",
    "evening": "傍晚",
    "night": "夜晚",
}

_DAY_LABELS = {
    "monday": "周一",
    "tuesday": "周二",
    "wednesday": "周三",
    "thursday": "周四",
    "friday": "周五",
    "saturday": "周六",
    "sunday": "周日",
}


async def get_user_profile(db: AsyncSession, user_id: int) -> UserProfileResponse:
    """Build unified user profile by querying all subsystems in parallel."""

    behavior_state, signals, recovery, temporal, session_count, satisfactions_with_date = (
        await asyncio.gather(
            _load_behavior_state(db, user_id),
            _load_top_signals(db, user_id),
            _load_recovery(db, user_id),
            _load_temporal(db, user_id),
            _count_sessions(db, user_id),
            _load_recent_satisfactions(db, user_id),
        )
    )

    last_satisfactions, last_outing_date = satisfactions_with_date
    is_cold_start = session_count < 5

    # Build summary stats
    total_outings = await _count_outings(db, user_id)
    avg_sat = (
        sum(last_satisfactions) / len(last_satisfactions)
        if last_satisfactions
        else None
    )
    streak = await _compute_streak(db, user_id)

    summary_stats = SummaryStats(
        total_sessions=session_count,
        total_outings=total_outings,
        avg_satisfaction=round(avg_sat, 1) if avg_sat else None,
        streak_days=streak,
    )

    # Build motivational context
    motivational_context = _build_motivational_context(
        last_satisfactions, behavior_state, recovery, streak, signals, last_outing_date
    )

    return UserProfileResponse(
        behavior_state=behavior_state,
        preferences=signals,
        recovery=recovery,
        temporal=temporal,
        summary_stats=summary_stats,
        motivational_context=motivational_context,
        cold_start=is_cold_start,
    )


async def _load_behavior_state(
    db: AsyncSession, user_id: int
) -> BehaviorStateSummary | None:
    result = await db.execute(
        select(UserBehaviorState).where(UserBehaviorState.user_id == user_id)
    )
    state = result.scalar_one_or_none()
    if not state:
        return None
    return BehaviorStateSummary(
        current_state=state.current_state or "unknown",
        momentum=state.momentum or 0.0,
        resistance_level=state.resistance_level or 0.0,
        fatigue_level=state.fatigue_level or 0.0,
    )


async def _load_top_signals(
    db: AsyncSession, user_id: int, limit: int = 5
) -> list[PreferenceSummary]:
    result = await db.execute(
        select(PreferenceSignal)
        .where(
            PreferenceSignal.user_id == user_id,
            PreferenceSignal.confidence >= 0.1,
        )
        .order_by(PreferenceSignal.confidence.desc())
        .limit(limit)
    )
    signals = result.scalars().all()
    return [
        PreferenceSummary(
            signal_key=s.signal_key,
            value=round(s.value, 3),
            confidence=round(s.confidence, 3),
        )
        for s in signals
    ]


async def _load_recovery(
    db: AsyncSession, user_id: int
) -> RecoverySummary | None:
    result = await db.execute(
        select(RecoveryCycleProfile).where(
            RecoveryCycleProfile.user_id == user_id
        )
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return None
    return RecoverySummary(
        recovery_velocity=profile.recovery_velocity or 0.0,
        resilience_score=profile.resilience_score or 0.0,
        stabilization_window=profile.stabilization_window or 0,
    )


async def _load_temporal(
    db: AsyncSession, user_id: int
) -> TemporalSummary | None:
    result = await db.execute(
        select(TemporalBehaviorProfile).where(
            TemporalBehaviorProfile.user_id == user_id
        )
    )
    profile = result.scalar_one_or_none()
    if not profile:
        return None

    # Extract preferred time slots from time_of_day_matrix
    time_slots: list[str] = []
    if profile.time_of_day_matrix:
        for slot, score in profile.time_of_day_matrix.items():
            if isinstance(score, (int, float)) and score > 0.3:
                label = _TIME_SLOT_LABELS.get(slot, slot)
                time_slots.append(label)

    # Extract preferred days from day_of_week_matrix
    days: list[str] = []
    if profile.day_of_week_matrix:
        for day, score in profile.day_of_week_matrix.items():
            if isinstance(score, (int, float)) and score > 0.3:
                label = _DAY_LABELS.get(day, day)
                days.append(label)

    freq = profile.session_frequency or 0.0

    return TemporalSummary(
        preferred_time_slots=time_slots,
        preferred_days=days,
        session_frequency=round(freq, 2),
    )


async def _count_sessions(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        select(func.count()).select_from(EmotionSession).where(
            EmotionSession.user_id == user_id
        )
    )
    return result.scalar() or 0


async def _count_outings(db: AsyncSession, user_id: int) -> int:
    """Count sessions where the user actually went out (went_out=True)."""
    from app.models.recommendation.recommendation import Recommendation

    result = await db.execute(
        select(func.count())
        .select_from(Recommendation)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.went_outcome == True,  # noqa: E712
        )
    )
    return result.scalar() or 0


async def _load_recent_satisfactions(
    db: AsyncSession, user_id: int, limit: int = 5
) -> tuple[list[int], datetime | None]:
    """Load satisfaction scores and last outing date from recent sessions."""
    from app.models.recommendation.recommendation import Recommendation

    result = await db.execute(
        select(Recommendation.satisfaction, Recommendation.created_at)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.satisfaction.isnot(None),
        )
        .order_by(Recommendation.created_at.desc())
        .limit(limit)
    )
    rows = result.all()
    satisfactions = [row[0] for row in rows if row[0] is not None]
    last_date = rows[0][1] if rows else None
    return satisfactions, last_date


async def _compute_streak(db: AsyncSession, user_id: int) -> int:
    """Compute consecutive days with outings."""
    from datetime import timedelta
    from app.models.recommendation.recommendation import Recommendation

    result = await db.execute(
        select(func.date(Recommendation.created_at))
        .where(
            Recommendation.user_id == user_id,
            Recommendation.went_outcome == True,  # noqa: E712
        )
        .distinct()
        .order_by(func.date(Recommendation.created_at).desc())
        .limit(30)
    )
    dates = [row[0] for row in result.all()]
    if not dates:
        return 0

    streak = 1
    for i in range(1, len(dates)):
        if (dates[i - 1] - dates[i]) == timedelta(days=1):
            streak += 1
        else:
            break
    return streak


def _build_motivational_context(
    satisfactions: list[int],
    behavior_state: BehaviorStateSummary | None,
    recovery: RecoverySummary | None,
    streak: int,
    preferences: list[PreferenceSummary],
    last_outing_date: datetime | None = None,
) -> MotivationalContext:
    """Derive motivational context from aggregated data."""
    now = datetime.now(timezone.utc)

    # Compute days since last outing
    days_since: int | None = None
    if last_outing_date:
        days_since = (now - last_outing_date).days

    # Determine emotion trend from recent satisfactions
    trend = "stable"
    if len(satisfactions) >= 3:
        if satisfactions[0] > satisfactions[-1]:
            trend = "improving"
        elif satisfactions[0] < satisfactions[-1]:
            trend = "declining"

    # Determine recovery phase
    phase = "early"
    if recovery:
        if recovery.resilience_score >= 0.7:
            phase = "stabilized"
        elif recovery.resilience_score >= 0.3:
            phase = "mid"

    # Build highlight
    highlight: str | None = None
    if streak >= 3:
        highlight = f"最近连续{streak}天出门了"
    elif preferences:
        top = preferences[0]
        key_map = {
            "quiet_space_preference": "安静的地方",
            "outdoor_affinity": "户外空间",
            "exploration_tendency": "探索新地方",
            "cultural_curiosity": "文化空间",
            "social_openness": "社交场所",
            "indoor_affinity": "室内空间",
            "active_lifestyle": "运动场所",
        }
        place_label = key_map.get(top.signal_key, top.signal_key)
        highlight = f"你似乎更喜欢{place_label}"

    return MotivationalContext(
        recent_emotion_trend=trend,
        days_since_last_outing=days_since,
        recovery_phase=phase,
        highlight=highlight,
    )
