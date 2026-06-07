"""BehaviorProbabilityEstimator — computes P(go_out | context).

Heuristic-based MVP.  Uses signals from UserBehaviorState + EmotionAnalysis
to produce a probability distribution over three outcomes:
  - go_out:  user is likely to act on a recommendation
  - stay_home: user will stay where they are
  - delay_action: user might act later today

Future: replace internals with a trained logistic regression model;
the interface (BehaviorProbability) stays the same.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

import structlog

from app.schemas.behavior import BehaviorProbability

logger = structlog.get_logger(__name__)

# --- Signal weights (domain knowledge, not learned) ---

_BASE_P_GO_OUT = 0.50  # neutral prior

# Additive modifiers
_W_EMOTION_VALENCE = 0.15  # positive valence → more likely to go out
_W_MOMENTUM = 0.10  # positive momentum → upward trend
_W_RESISTANCE = 0.20  # high resistance → less likely
_W_PATTERN_MATCH = 0.08  # current emotion matches a success pattern

# Multiplicative modifiers
_W_ACTIVATION_CAPACITY = 0.5  # scales the final result (0.5 = partial influence)

# Fatigue penalty
_W_FATIGUE = 0.15

# Recency decay (days since last outing → probability adjustment)
_RECENCY_TABLE = {
    0: 0.0,  # outing today → no bonus
    1: 0.08,  # yesterday
    2: 0.06,
    3: 0.04,
    7: 0.02,
    14: 0.0,
}


def _compute_recency_bonus(last_outing_at: datetime | None) -> float:
    """Bonus from recency of last outing.

    If user went out recently → slight positive (momentum).
    If user hasn't gone out in a long time → revert to base rate.
    """
    if last_outing_at is None:
        return 0.0

    now = datetime.now(timezone.utc)
    if last_outing_at.tzinfo is None:
        last_outing_at = last_outing_at.replace(tzinfo=timezone.utc)

    days = (now - last_outing_at).days

    if days <= 0:
        return 0.0
    if days == 1:
        return 0.08
    if days <= 3:
        return 0.06
    if days <= 7:
        return 0.03
    if days <= 14:
        return 0.0
    # > 14 days: slight negative (revert to cold)
    return -0.05


def _compute_fatigue_penalty(
    fatigue_level: float, emotion_intensity: float
) -> float:
    """Penalty from fatigue + high emotion intensity."""
    combined = (fatigue_level * 0.6) + (emotion_intensity * 0.4)
    return combined * _W_FATIGUE


def _time_of_day_factor() -> float:
    """Time-of-day multiplier.  People are less likely to go out late at night."""
    hour = datetime.now().hour
    if 7 <= hour <= 10:
        return 0.95  # morning — slightly lower (preparing)
    if 11 <= hour <= 17:
        return 1.0  # afternoon — peak willingness
    if 18 <= hour <= 21:
        return 0.95  # evening — still OK
    if 22 <= hour or hour <= 5:
        return 0.80  # late night / early morning — lower
    return 1.0


def _signal_quality(feedback_count: int) -> str:
    if feedback_count < 2:
        return "cold_start"
    if feedback_count < 6:
        return "low"
    return "high"


def is_first_session_state(behavior_state: str | None) -> bool:
    """Check if the behavior state indicates a first-session cold start."""
    return behavior_state == "first_session"


def _confidence_from_quality(quality: str) -> float:
    return {"cold_start": 0.3, "low": 0.5, "high": 0.8}.get(quality, 0.3)


def estimate_probability(
    *,
    success_signal: float,
    momentum: float,
    resistance_level: float,
    activation_capacity: float,
    fatigue_level: float,
    emotion_valence: float,  # -1.0 to 1.0
    emotion_intensity: float,  # 0.0 to 1.0
    recent_patterns: list[str],
    emotion_label: str,
    last_outing_at: datetime | None,
    feedback_count: int,
    place_type_success: dict[str, float] | None = None,
) -> BehaviorProbability:
    """Compute behavior probability distribution from signals.

    Pure function — no side effects, no DB access.
    place_type_success: per-place-type success rates from past feedback.
    """

    # --- Base rate ---
    p_go = _BASE_P_GO_OUT

    # --- Additive modifiers ---
    # Positive valence boost
    if emotion_valence > 0:
        p_go += _W_EMOTION_VALENCE * emotion_valence

    # Momentum boost
    p_go += _W_MOMENTUM * max(0.0, momentum)

    # Resistance penalty
    p_go -= _W_RESISTANCE * resistance_level

    # Pattern match bonus (does current emotion match a known success pattern?)
    for pattern in recent_patterns:
        if emotion_label and emotion_label.lower() in pattern.lower():
            p_go += _W_PATTERN_MATCH
            break

    # Place type success bonus: if user has high success rate with any place type,
    # boost P(go_out) — they know good places exist
    if place_type_success:
        avg_success = sum(place_type_success.values()) / len(place_type_success)
        if avg_success > 0.5:
            p_go += 0.05 * avg_success  # up to +0.05

    # Recency bonus
    p_go += _compute_recency_bonus(last_outing_at)

    # Fatigue penalty
    p_go -= _compute_fatigue_penalty(fatigue_level, emotion_intensity)

    # --- Multiplicative modifiers ---
    p_go *= _W_ACTIVATION_CAPACITY * activation_capacity + (1 - _W_ACTIVATION_CAPACITY)
    p_go *= _time_of_day_factor()

    # --- Clamp ---
    p_go = max(0.05, min(0.90, p_go))

    # --- Distribute remainder ---
    p_stay = (1.0 - p_go) * 0.75
    p_delay = (1.0 - p_go) * 0.25

    # Ensure valid distribution
    total = p_go + p_stay + p_delay
    p_go /= total
    p_stay /= total
    p_delay /= total

    quality = _signal_quality(feedback_count)

    prob = BehaviorProbability(
        p_go_out=round(p_go, 4),
        p_stay_home=round(p_stay, 4),
        p_delay_action=round(p_delay, 4),
        confidence=round(_confidence_from_quality(quality), 2),
        signal_quality=quality,
    )

    logger.debug(
        "behavior.probability.estimated",
        p_go_out=prob.p_go_out,
        p_stay_home=prob.p_stay_home,
        signal_quality=quality,
        momentum=momentum,
        resistance=resistance_level,
    )

    return prob
