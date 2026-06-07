"""BehaviorAggregator — derives behavioral state from feedback outcomes.

Converts InteractionLog events + Recommendation feedback into
behavioral state mutations. This is the core computation layer
for Phase A Runtime Causality.

All methods are pure computation — no side effects, no DB writes.
The orchestration function `compute()` reads DB and returns a
UserBehaviorState dict ready for persistence.
"""

from __future__ import annotations

from datetime import datetime, timezone

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Recommendation
from app.models.infra.interaction_log import InteractionLog

logger = structlog.get_logger(__name__)

# Behavioral states in order of "activation level"
STATE_ORDER = ["first_session", "frozen", "resistant", "recovering", "activated", "exploratory", "overloaded"]

# Minimum feedbacks needed for reliable state derivation
MIN_FEEDBACKS_FOR_STATE = 2
MIN_FEEDBACKS_FOR_MOMENTUM = 4


def compute_state(feedbacks: list[dict]) -> str:
    """Derive behavioral state from recent feedback outcomes.

    Args:
        feedbacks: List of dicts with keys: went_out (bool), satisfaction (int|None),
                   intensity (float|None), archetype (str|None), created_at (datetime)

    Returns:
        One of: frozen, resistant, activated, exploratory, recovering, overloaded
    """
    if len(feedbacks) < MIN_FEEDBACKS_FOR_STATE:
        return "resistant"  # cold start: assume resistant

    recent = feedbacks[-5:]  # last 5 sessions

    success_count = sum(
        1 for f in recent
        if f.get("went_out") and f.get("satisfaction") and f["satisfaction"] >= 3
    )

    # Frozen: no successful outings in recent sessions
    if success_count == 0:
        return "frozen"

    # Overloaded: high success but consistently high-intensity emotions
    went_out_feedbacks = [f for f in recent if f.get("went_out")]
    if (
        len(went_out_feedbacks) >= 2
        and all(f.get("intensity") and f["intensity"] > 7 for f in went_out_feedbacks)
    ):
        return "overloaded"

    # Exploratory: high success with diverse archetypes
    if success_count >= 4:
        archetypes = set(
            f["archetype"] for f in recent
            if f.get("went_out") and f.get("archetype")
        )
        if len(archetypes) >= 3:
            return "exploratory"
        return "activated"

    # Recovering: improving trajectory
    if len(feedbacks) >= 4:
        first_half = feedbacks[-4:-2]
        second_half = feedbacks[-2:]
        first_success = sum(1 for f in first_half if f.get("went_out")) / max(len(first_half), 1)
        second_success = sum(1 for f in second_half if f.get("went_out")) / max(len(second_half), 1)
        if second_success > first_success:
            return "recovering"

    # Resistant: some success but inconsistent
    if success_count >= 2:
        return "resistant"

    return "frozen"


def compute_momentum(feedbacks: list[dict]) -> float:
    """Compute momentum from success signal slope over last 10 sessions.

    Returns:
        Float from -1.0 (regressing) to 1.0 (improving)
    """
    if len(feedbacks) < MIN_FEEDBACKS_FOR_MOMENTUM:
        return 0.0

    recent = feedbacks[-10:]
    n = len(recent)

    # Compute success signal per session (1.0 if went_out+satisfied, 0.0 otherwise)
    signals = [
        1.0 if f.get("went_out") and f.get("satisfaction") and f["satisfaction"] >= 3 else 0.0
        for f in recent
    ]

    # Simple linear regression slope
    x_mean = (n - 1) / 2.0
    y_mean = sum(signals) / n

    numerator = sum((i - x_mean) * (signals[i] - y_mean) for i in range(n))
    denominator = sum((i - x_mean) ** 2 for i in range(n))

    if denominator == 0:
        return 0.0

    slope = numerator / denominator

    # Clamp to [-1.0, 1.0]
    return max(-1.0, min(1.0, slope * 2.0))


def compute_resistance(feedbacks: list[dict]) -> float:
    """Compute action resistance from feedback outcomes.

    Returns:
        Float from 0.0 (no resistance) to 1.0 (very resistant)
    """
    if not feedbacks:
        return 0.5  # neutral default

    recent = feedbacks[-10:]
    no_go_count = sum(1 for f in recent if not f.get("went_out"))
    return no_go_count / len(recent)


def compute_activation_capacity(feedbacks: list[dict]) -> float:
    """Compute capacity to take action from recent success rate.

    Returns:
        Float from 0.0 (no capacity) to 1.0 (full capacity)
    """
    if not feedbacks:
        return 0.5

    recent = feedbacks[-10:]
    success_count = sum(
        1 for f in recent
        if f.get("went_out") and f.get("satisfaction") and f["satisfaction"] >= 3
    )
    return success_count / len(recent)


def compute_success_signal(feedbacks: list[dict]) -> float:
    """Compute rolling success rate from feedback outcomes.

    Returns:
        Float from 0.0 to 1.0
    """
    if not feedbacks:
        return 0.0

    recent = feedbacks[-10:]
    success_count = sum(
        1 for f in recent
        if f.get("went_out") and f.get("satisfaction") and f["satisfaction"] >= 3
    )
    return success_count / len(recent)


def compute_fatigue_level(feedbacks: list[dict]) -> float:
    """Compute fatigue from recent high-intensity emotions + low satisfaction.

    High fatigue = user has been trying but getting little reward.
    Returns 0.0 (no fatigue) to 1.0 (very fatigued).
    """
    if len(feedbacks) < 2:
        return 0.0

    recent = feedbacks[-5:]
    fatigue_signals = 0.0

    for f in recent:
        intensity = f.get("intensity") or 0.5
        went_out = f.get("went_out", False)
        satisfaction = f.get("satisfaction")

        # High intensity + didn't go out = draining
        if not went_out and intensity > 6:
            fatigue_signals += 0.2

        # Went out but low satisfaction = unrewarding
        if went_out and satisfaction and satisfaction < 3:
            fatigue_signals += 0.15

    # Normalize to 0.0-1.0
    return min(1.0, fatigue_signals)


def compute_recency_decay(last_outing_at: datetime | None) -> float:
    """Compute freshness decay from last outing date.

    Returns 0.0 (very stale / no recent outing) to 1.0 (recently went out).
    """
    if last_outing_at is None:
        return 0.0

    now = datetime.now(timezone.utc)
    if last_outing_at.tzinfo is None:
        last_outing_at = last_outing_at.replace(tzinfo=timezone.utc)

    days = (now - last_outing_at).days

    if days <= 1:
        return 1.0
    if days <= 3:
        return 0.8
    if days <= 7:
        return 0.6
    if days <= 14:
        return 0.4
    return 0.2


def compute_place_type_success(feedbacks: list[dict]) -> dict[str, float]:
    """Compute success rate per place_type (activity_type).

    Returns dict like {"cafe": 0.7, "park": 0.3}.
    Success = went_out=True AND satisfaction >= 3.
    Minimum 2 data points per type to include.
    """
    totals: dict[str, int] = {}
    successes: dict[str, int] = {}

    for fb in feedbacks:
        place_type = fb.get("place_type")
        if not place_type:
            continue
        totals[place_type] = totals.get(place_type, 0) + 1
        if fb.get("went_out") and fb.get("satisfaction") and fb["satisfaction"] >= 3:
            successes[place_type] = successes.get(place_type, 0) + 1

    result = {}
    for pt, total in totals.items():
        if total >= 2:
            result[pt] = round(successes.get(pt, 0) / total, 2)

    return result


def compute_intervention_type_success(feedbacks: list[dict]) -> dict[str, float]:
    """Compute success rate per intervention_type (experiment variant / policy).

    Returns dict like {"empathy_only": 0.0, "gentle_push": 0.6}.
    Success = went_out=True AND satisfaction >= 3.
    Minimum 2 data points per type to include.
    """
    totals: dict[str, int] = {}
    successes: dict[str, int] = {}

    for fb in feedbacks:
        intervention = fb.get("intervention_type")
        if not intervention:
            continue
        totals[intervention] = totals.get(intervention, 0) + 1
        if fb.get("went_out") and fb.get("satisfaction") and fb["satisfaction"] >= 3:
            successes[intervention] = successes.get(intervention, 0) + 1

    result = {}
    for it, total in totals.items():
        if total >= 2:
            result[it] = round(successes.get(it, 0) / total, 2)

    return result


def extract_patterns(logs: list[dict]) -> list[str]:
    """Extract recurring behavioral patterns from InteractionLog events.

    Looks for patterns like:
    - "prefers_cafe_when_stressed" (cafe archetype + stress emotion)
    - "night_walk_success" (walk archetype + night time + success)
    - "low_pressure_works" (low-pressure interventions succeed)
    """
    patterns: list[str] = []

    # Collect feedback-submitted events with their data
    feedback_events = [l for l in logs if l.get("event_type") == "feedback_submitted"]

    if len(feedback_events) < 3:
        return patterns

    # Pattern: archetype + emotion combination success
    archetype_emotion_success: dict[str, int] = {}
    archetype_emotion_total: dict[str, int] = {}

    for event in feedback_events:
        data = event.get("event_data", {})
        archetype = data.get("archetype")
        emotion = data.get("emotion")
        went_out = data.get("went_out", False)

        if archetype and emotion:
            key = f"{archetype}_{emotion}"
            archetype_emotion_total[key] = archetype_emotion_total.get(key, 0) + 1
            if went_out:
                archetype_emotion_success[key] = archetype_emotion_success.get(key, 0) + 1

    # Find patterns with >60% success rate and 2+ occurrences
    for key, total in archetype_emotion_total.items():
        if total >= 2:
            success = archetype_emotion_success.get(key, 0)
            if success / total > 0.6:
                parts = key.split("_", 1)
                if len(parts) == 2:
                    patterns.append(f"prefers_{parts[0]}_when_{parts[1]}")

    # Pattern: low-pressure success
    low_pressure_events = [
        e for e in feedback_events
        if e.get("event_data", {}).get("intervention_type") in ("low_pressure_activation", "gentle_accompaniment")
    ]
    if len(low_pressure_events) >= 2:
        low_pressure_success = sum(1 for e in low_pressure_events if e.get("event_data", {}).get("went_out"))
        if low_pressure_success / len(low_pressure_events) > 0.6:
            patterns.append("low_pressure_works")

    return patterns[:5]  # cap at 5 patterns


# ---------------------------------------------------------------------------
# DB Orchestration
# ---------------------------------------------------------------------------

async def _fetch_feedback_records(
    db: AsyncSession, user_id: int, limit: int = 10
) -> list[dict]:
    """Fetch recent feedback records for a user from Recommendations.

    Enriches each record with archetype (from RecommendationItem.metadata_)
    and emotion (from EmotionAnalysis via EmotionSession).
    """
    query = (
        select(
            Recommendation.went_outcome,
            Recommendation.satisfaction,
            Recommendation.mood_after,
            Recommendation.outcome_score,
            Recommendation.feedback_at,
            Recommendation.created_at,
            Recommendation.session_id,
        )
        .where(
            Recommendation.user_id == user_id,
            Recommendation.feedback_status == "completed",
        )
        .order_by(Recommendation.created_at.desc())
        .limit(limit)
    )
    result = await db.execute(query)
    rows = result.all()

    records = []
    for row in rows:
        rec_dict = {
            "went_out": row.went_outcome,
            "satisfaction": row.satisfaction,
            "mood_after": row.mood_after,
            "outcome_score": row.outcome_score,
            "feedback_at": row.feedback_at,
            "created_at": row.created_at,
            "session_id": row.session_id,
        }

        # Enrich with archetype and emotion from related models
        try:
            rec_obj = await db.get(Recommendation, row.session_id, options=[])
            if rec_obj and rec_obj.items:
                meta = rec_obj.items[0].metadata_ or {}
                rec_dict["archetype"] = meta.get("space_archetype")
                rec_dict["place_type"] = meta.get("activity_type")
            if rec_obj and rec_obj.session and rec_obj.session.emotion_analysis:
                rec_dict["emotion"] = rec_obj.session.emotion_analysis.primary_emotion
        except Exception:
            pass  # Non-fatal: patterns will be empty but state computation still works

        records.append(rec_dict)

    return records


async def _fetch_interaction_logs(
    db: AsyncSession, user_id: int, limit: int = 50
) -> list[dict]:
    """Fetch recent interaction logs for a user."""
    query = (
        select(
            InteractionLog.event_type,
            InteractionLog.event_data,
            InteractionLog.created_at,
        )
        .where(InteractionLog.user_id == user_id)
        .order_by(InteractionLog.created_at.desc())
        .limit(limit)
    )
    result = await db.execute(query)
    rows = result.all()

    return [
        {
            "event_type": row.event_type,
            "event_data": row.event_data or {},
            "created_at": row.created_at,
        }
        for row in rows
    ]


async def compute(
    db: AsyncSession,
    user_id: int,
    session_count: int = 0,
) -> dict:
    """Orchestrate behavioral state computation from DB data.

    Returns a dict ready for BehaviorStateRepository.upsert().
    """
    feedbacks = await _fetch_feedback_records(db, user_id, limit=10)
    logs = await _fetch_interaction_logs(db, user_id, limit=50)

    current_state = compute_state(feedbacks)

    # Cold-start override: first 3 sessions with no behavioral history → first_session
    if session_count <= 3 and not feedbacks:
        current_state = "first_session"
    momentum = compute_momentum(feedbacks)
    resistance = compute_resistance(feedbacks)
    activation = compute_activation_capacity(feedbacks)
    success = compute_success_signal(feedbacks)
    fatigue = compute_fatigue_level(feedbacks)
    patterns = extract_patterns(logs)

    # Get last emotion and archetype from enriched feedback records
    # (now populated from RecommendationItem.metadata_ + EmotionAnalysis)
    last_emotion = None
    last_archetype = None
    for fb in feedbacks:
        if fb.get("emotion"):
            last_emotion = fb["emotion"]
        if fb.get("archetype"):
            last_archetype = fb["archetype"]
        if last_emotion and last_archetype:
            break

    # Compute per-type success rates for learning loop
    place_type_success = compute_place_type_success(feedbacks)
    intervention_type_success = compute_intervention_type_success(feedbacks)

    logger.info(
        "behavior.aggregator.computed",
        user_id=user_id,
        state=current_state,
        momentum=round(momentum, 3),
        resistance=round(resistance, 3),
        feedback_count=len(feedbacks),
    )

    return {
        "current_state": current_state,
        "momentum": round(momentum, 4),
        "resistance_level": round(resistance, 4),
        "activation_capacity": round(activation, 4),
        "fatigue_level": round(fatigue, 4),
        "last_emotion": last_emotion,
        "last_archetype": last_archetype,
        "last_intervention": None,
        "recent_patterns": patterns,
        "place_type_success": place_type_success,
        "intervention_type_success": intervention_type_success,
        "trajectory": [],  # managed separately by state update
        "success_signal": round(success, 4),
        # P3.2: Preference signal fields (populated externally by PreferenceExtractionService)
        "preference_signals": None,
        "recovery_patterns": None,
        "behavioral_rhythm": None,
        "intervention_sensitivity": 0.5,
    }
