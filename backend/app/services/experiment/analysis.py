"""Experiment analysis — computes behavioral metrics per variant.

Supports both legacy session-based analysis and new attribution-based
state-stratified analysis (Behavioral Experiment Runtime v1).
"""

from datetime import datetime, timezone

import structlog
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.emotion.emotion_session import EmotionSession
from app.models.infra.interaction_log import InteractionLog
from app.models.recommendation.recommendation import Recommendation

logger = structlog.get_logger(__name__)

# Minimum sessions per user to include in analysis
MIN_SESSIONS_PER_USER = 5

# Minimum samples per state-variant cell for stratified analysis
MIN_CELL_SAMPLES = 30


async def compute_variant_metrics(
    db: AsyncSession,
    experiment_id: str,
) -> dict[str, dict]:
    """Compute behavioral metrics per variant for the given experiment.

    Returns a dict keyed by variant name with metrics:
    - user_count: number of users in variant
    - session_count: total sessions
    - action_rate: #sessions with recommendation_clicked / #sessions with recommendation_delivered
    - avg_session_duration: average seconds between session start and completion
    - scroll_back_rate: #sessions with scroll_back_detected / #sessions with result_page_viewed
    - text_selection_rate: #sessions with text_selection_detected / #sessions with result_page_viewed
    """
    # Get all sessions with experiment context for this experiment
    sessions_stmt = (
        select(EmotionSession)
        .where(
            EmotionSession.experiment_context["experiment_id"].as_string() == experiment_id
        )
        .order_by(EmotionSession.started_at.desc())
    )
    result = await db.execute(sessions_stmt)
    sessions = result.scalars().all()

    if not sessions:
        return {}

    # Group by variant
    variant_sessions: dict[str, list] = {}
    for session in sessions:
        ctx = session.experiment_context or {}
        variant = ctx.get("variant", "unknown")
        variant_sessions.setdefault(variant, []).append(session)

    metrics = {}
    for variant, var_sessions in variant_sessions.items():
        session_ids = [s.id for s in var_sessions]

        # Count unique users
        user_ids = set(s.user_id for s in var_sessions)

        # Count delivered and clicked events
        delivered_count = await _count_events(db, session_ids, "recommendation_delivered")
        clicked_count = await _count_events(db, session_ids, "recommendation_clicked")
        scroll_back_count = await _count_events(db, session_ids, "scroll_back_detected")
        text_selection_count = await _count_events(db, session_ids, "text_selection_detected")
        page_view_count = await _count_events(db, session_ids, "result_page_viewed")

        # Compute rates
        action_rate = clicked_count / delivered_count if delivered_count > 0 else 0.0
        scroll_back_rate = scroll_back_count / page_view_count if page_view_count > 0 else 0.0
        text_selection_rate = text_selection_count / page_view_count if page_view_count > 0 else 0.0

        # Average session duration (completed sessions only)
        durations = []
        for s in var_sessions:
            if s.started_at and s.completed_at:
                delta = (s.completed_at - s.started_at).total_seconds()
                durations.append(delta)
        avg_duration = sum(durations) / len(durations) if durations else 0.0

        metrics[variant] = {
            "user_count": len(user_ids),
            "session_count": len(var_sessions),
            "action_rate": round(action_rate, 4),
            "scroll_back_rate": round(scroll_back_rate, 4),
            "text_selection_rate": round(text_selection_rate, 4),
            "avg_session_duration_s": round(avg_duration, 1),
            "delivered_count": delivered_count,
            "clicked_count": clicked_count,
        }

    return metrics


async def _count_events(
    db: AsyncSession,
    session_ids: list[int],
    event_type: str,
) -> int:
    """Count occurrences of an event type across the given sessions."""
    if not session_ids:
        return 0

    stmt = (
        select(func.count())
        .select_from(InteractionLog)
        .where(
            InteractionLog.session_id.in_(session_ids),
            InteractionLog.event_type == event_type,
        )
    )
    result = await db.execute(stmt)
    return result.scalar() or 0


async def compute_state_stratified_metrics(
    db: AsyncSession,
    experiment_id: str,
) -> dict[str, dict[str, dict]]:
    """Compute variant metrics segmented by behavioral state from attribution data.

    Uses attribution records + exposure behavioral_state_snapshot to segment
    results by (variant, state_label). Returns nested dict:
    {state_label: {variant_name: metrics_dict}}

    Cells with N < MIN_CELL_SAMPLES are marked with is_insufficient=True.
    Backward compatible — existing callers of compute_variantMetrics unaffected.
    """
    from app.models.experiment.experiment_definition import ExperimentDefinition
    from app.models.experiment.attribution_record import AttributionRecord
    from app.models.experiment.exposure_record import ExposureRecord

    # Get experiment definition
    defn_result = await db.execute(
        select(ExperimentDefinition).where(
            ExperimentDefinition.experiment_id == experiment_id
        )
    )
    definition = defn_result.scalar_one_or_none()
    if definition is None:
        return {}

    # Get all attribution records for this experiment
    attr_result = await db.execute(
        select(AttributionRecord).where(
            AttributionRecord.experiment_definition_id == definition.id
        )
    )
    attributions = list(attr_result.scalars().all())
    if not attributions:
        return {}

    # Load exposures for state snapshots
    exposure_ids = list({a.exposure_record_id for a in attributions})
    exposure_result = await db.execute(
        select(ExposureRecord).where(ExposureRecord.id.in_(exposure_ids))
    )
    exposures = {e.id: e for e in exposure_result.scalars().all()}

    # Group by (state_label, variant)
    cells: dict[tuple[str, str], list] = {}
    for attr in attributions:
        exposure = exposures.get(attr.exposure_record_id)
        if not exposure:
            continue
        state_label = "unknown"
        if exposure.behavioral_state_snapshot:
            state_label = exposure.behavioral_state_snapshot.get("state_label", "unknown")
        key = (state_label, attr.variant_name)
        cells.setdefault(key, []).append(attr)

    # Compute metrics per cell
    result: dict[str, dict[str, dict]] = {}
    for (state_label, variant_name), attrs in cells.items():
        n = len(attrs)
        action_count = sum(1 for a in attrs if a.evaluation_window == "24h")
        action_rate = action_count / n if n > 0 else 0.0

        result.setdefault(state_label, {})[variant_name] = {
            "sample_size": n,
            "action_rate": round(action_rate, 4),
            "is_insufficient": n < MIN_CELL_SAMPLES,
        }

    return result
