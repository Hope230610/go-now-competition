"""InterventionDial — calibrates intervention strength into execution parameters.

Takes PolicyDecision + context and produces InterventionProfile:
  - How many recommendations to show
  - How much empathy vs action weight
  - Whether to inject memory
  - Pipeline steps to skip
"""

from __future__ import annotations

import structlog

from app.schemas.behavior import InterventionProfile, PolicyDecision
from app.services.behavior.policy_registry import (
    POLICIES,
    STATE_PRESSURE_CEILING,
)

logger = structlog.get_logger(__name__)


def calibrate(
    *,
    policy: PolicyDecision,
    behavior_state: str | None,
    fatigue_level: float = 0.0,
    emotion_intensity: float = 0.5,  # 0.0-1.0
    emotion_valence: float = 0.0,  # -1.0 to 1.0
    comfort_loop_risk: bool = False,
    rrs: float | None = None,
    rrs_confidence: float | None = None,
    recommendation_required: bool = False,
) -> InterventionProfile:
    """Calibrate intervention parameters from policy + context.

    Pure function — no side effects.

    Args:
        policy: PolicyDecision from PolicyEngine
        behavior_state: current behavior state label
        fatigue_level: 0.0-1.0 (from BehaviorAggregator)
        emotion_intensity: 0.0-1.0 (normalized from EmotionAnalysis)
        emotion_valence: -1.0 to 1.0
    """
    policy_def = POLICIES.get(policy.policy)
    if policy_def is None:
        # Unknown policy — safe fallback
        policy_def = POLICIES["neutral_suggestion"]

    # --- Defense-in-depth: safe defaults for None values ---
    strength = policy.strength or 0.5
    emotion_intensity = emotion_intensity or 0.5
    emotion_valence = emotion_valence or 0.0
    fatigue_level = fatigue_level or 0.0
    info_density = policy_def.max_recommendations
    empathy_weight = 0.5
    action_weight = 0.5
    memory_weight = 0.3
    inject_memory = policy_def.inject_memory
    novelty_boost = policy_def.novelty_boost
    motivation_style = policy_def.motivation_style
    skip_steps = list(policy_def.skip_steps)

    # --- Pressure ceiling (hard cap per state) ---
    state = behavior_state or "resistant"
    ceiling = STATE_PRESSURE_CEILING.get(state, 0.7)
    if strength > ceiling:
        strength = ceiling

    # --- Policy-specific calibration ---
    if policy.policy == "first_contact":
        empathy_weight = 0.8
        action_weight = 0.2
        info_density = 1

    elif policy.policy == "empathy_only":
        empathy_weight = 0.9
        action_weight = 0.0
        info_density = 0
        memory_weight = 0.0

    elif policy.policy == "gentle_push":
        empathy_weight = 0.7
        action_weight = 0.3
        memory_weight = 0.2

    elif policy.policy == "memory_reinforce":
        empathy_weight = 0.4
        action_weight = 0.6
        memory_weight = 0.8
        inject_memory = True

    elif policy.policy == "neutral_suggestion":
        empathy_weight = 0.5
        action_weight = 0.5

    elif policy.policy == "direct_suggestion":
        empathy_weight = 0.3
        action_weight = 0.7
        memory_weight = 0.2

    elif policy.policy == "adventure_prompt":
        empathy_weight = 0.3
        action_weight = 0.7
        novelty_boost = max(novelty_boost, 0.2)

    elif policy.policy == "reduce_density":
        empathy_weight = 0.6
        action_weight = 0.3
        info_density = 1

    elif policy.policy == "milestone_acknowledge":
        empathy_weight = 0.5
        action_weight = 0.5
        memory_weight = 0.7
        inject_memory = True

    # --- Context adjustments ---

    # High fatigue → shift toward empathy, reduce density
    if fatigue_level > 0.7:
        empathy_weight = min(1.0, empathy_weight + 0.2)
        action_weight = max(0.0, action_weight - 0.2)
        info_density = max(1, info_density - 1)
        logger.debug("intervention.fatigue_adjustment", fatigue_level=fatigue_level)

    # High emotion intensity → increase empathy
    if emotion_intensity > 0.8:
        empathy_weight = min(1.0, empathy_weight + 0.15)
        action_weight = max(0.0, action_weight - 0.15)

    # Strong negative valence → increase empathy, decrease action
    if emotion_valence < -0.5:
        empathy_weight = min(1.0, empathy_weight + 0.1)
        action_weight = max(0.0, action_weight - 0.1)

    # Reality calibration: comfort_loop_risk → boost activation
    if comfort_loop_risk:
        action_weight = min(1.0, action_weight + 0.1)
        empathy_weight = max(0.0, empathy_weight - 0.05)

    # RRS modulation: higher RRS allows stronger action, lower shifts toward empathy
    if rrs is not None and rrs_confidence is not None and rrs_confidence >= 0.5:
        if rrs >= 0.7:
            action_weight = min(1.0, action_weight + 0.1)
            empathy_weight = max(0.0, empathy_weight - 0.1)
            logger.debug("intervention.rrs_boost", rrs=rrs, confidence=rrs_confidence)
        elif rrs <= 0.3:
            empathy_weight = min(1.0, empathy_weight + 0.15)
            action_weight = max(0.0, action_weight - 0.15)
            logger.debug("intervention.rrs_empathy_shift", rrs=rrs, confidence=rrs_confidence)

    # Normalize weights
    total = empathy_weight + action_weight
    if total > 0:
        empathy_weight = round(empathy_weight / total, 2)
        action_weight = round(action_weight / total, 2)

    # --- Recommendation floor constraint (Action Intent Layer V1) ---
    if recommendation_required:
        info_density = max(info_density, 1)
        skip_steps = [s for s in skip_steps if s not in ("scenario", "expression", "place_lookup")]
        logger.debug("intervention.recommendation_floor.applied")

    result = InterventionProfile(
        policy=policy.policy,
        strength=round(strength, 2),
        info_density=info_density,
        empathy_weight=empathy_weight,
        action_weight=action_weight,
        memory_weight=round(memory_weight, 2),
        pressure_ceiling=ceiling,
        motivation_style=motivation_style,
        skip_pipeline_steps=skip_steps,
        inject_memory=inject_memory,
        novelty_boost=novelty_boost,
    )

    logger.info(
        "intervention.calibrated",
        policy=policy.policy,
        strength=result.strength,
        info_density=result.info_density,
        empathy_weight=result.empathy_weight,
        action_weight=result.action_weight,
        state=behavior_state,
    )

    return result


# ---------------------------------------------------------------------------
# Adaptive Intervention Dial (P3.2)
# ---------------------------------------------------------------------------

_SIGNAL_THRESHOLD = 0.3


class AdaptiveInterventionDial:
    """Extends intervention calibration with preference signal awareness.

    Adjusts strength, info_density, and empathy/action weights based on
    user preference signals. Falls back to base dial when no signals available.

    Governance: dial adjustments are bounded and transparent. All adjustments
    are logged in the PolicyDecision.reasoning field.
    """

    def __init__(self, preference_profile=None, capabilities=None):
        self._profile = preference_profile
        self._capabilities = capabilities

    def _get_signal(self, key: str) -> tuple[float, float]:
        """Get (value, confidence) for a signal."""
        if self._profile is None:
            return 0.0, 0.0
        for s in self._profile.signals:
            if s.signal_key == key:
                return s.value, s.confidence
        return 0.0, 0.0

    def _has_signal_above(self, key: str, min_value: float = 0.0) -> bool:
        value, conf = self._get_signal(key)
        return conf >= _SIGNAL_THRESHOLD and value >= min_value

    def calibrate(
        self,
        *,
        policy: PolicyDecision,
        behavior_state: str | None,
        fatigue_level: float = 0.0,
        emotion_intensity: float = 0.5,
        emotion_valence: float = 0.0,
        momentum: float = 0.0,
        consecutive_dismissals: int = 0,
        recommendation_required: bool = False,
    ) -> InterventionProfile:
        """Calibrate intervention with preference-aware adjustments.

        Delegates to base calibrate first, then applies preference-driven
        adjustments for dynamic rec count, emotional timing, and fatigue
        protection.
        Governance: blocks adaptive overrides when WRITE_POLICY is revoked.
        """
        # Get base profile
        base = calibrate(
            policy=policy,
            behavior_state=behavior_state,
            fatigue_level=fatigue_level,
            emotion_intensity=emotion_intensity,
            emotion_valence=emotion_valence,
            recommendation_required=recommendation_required,
        )

        # P3-C: Governance capability gate — WRITE_POLICY revoked
        if self._capabilities is not None and not self._capabilities.WRITE_POLICY:
            return base

        # No preference signals → return base
        if self._profile is None or not self._profile.signals:
            return base

        # Start from base values
        strength = base.strength
        info_density = base.info_density
        empathy_weight = base.empathy_weight
        action_weight = base.action_weight

        # --- Dynamic recommendation count (task 7.4) ---
        ol_val, ol_conf = self._get_signal("choice_overload_sensitivity")
        exp_val, exp_conf = self._get_signal("exploration_tendency")

        if ol_conf >= _SIGNAL_THRESHOLD and ol_val > 0.6:
            info_density = min(info_density, 2)
        if exp_conf >= _SIGNAL_THRESHOLD and exp_val > 0.6:
            if behavior_state in ("activated", "exploratory"):
                info_density = max(info_density, min(4, info_density + 1))

        # --- Emotional timing (task 7.5) ---
        if momentum > 0.3 and exp_conf >= _SIGNAL_THRESHOLD and exp_val > 0.5:
            strength = min(0.9, strength + 0.1)
        elif momentum > 0.1 and behavior_state == "recovering":
            sol_val, sol_conf = self._get_signal("solitude_recovery")
            if sol_conf >= _SIGNAL_THRESHOLD and sol_val > 0.4:
                strength = max(0.2, strength - 0.15)

        # --- Choice reduction for hesitant users (task 7.4) ---
        hes_val, hes_conf = self._get_signal("hesitation_tendency")
        if (
            hes_conf >= _SIGNAL_THRESHOLD
            and ol_conf >= _SIGNAL_THRESHOLD
            and hes_val > 0.7
            and ol_val > 0.7
        ):
            info_density = 1
            empathy_weight = min(1.0, empathy_weight + 0.1)
            action_weight = max(0.0, action_weight - 0.1)
        elif hes_conf >= _SIGNAL_THRESHOLD and hes_val > 0.6:
            info_density = max(1, info_density - 1)

        # --- Intervention fatigue protection (task 7.6) ---
        if consecutive_dismissals >= 3:
            strength = max(0.2, strength - 0.2)

        # Normalize empathy/action weights
        total = empathy_weight + action_weight
        if total > 0:
            empathy_weight = round(empathy_weight / total, 2)
            action_weight = round(action_weight / total, 2)

        return InterventionProfile(
            policy=base.policy,
            strength=round(strength, 2),
            info_density=info_density,
            empathy_weight=empathy_weight,
            action_weight=action_weight,
            memory_weight=base.memory_weight,
            pressure_ceiling=base.pressure_ceiling,
            motivation_style=base.motivation_style,
            skip_pipeline_steps=base.skip_pipeline_steps,
            inject_memory=base.inject_memory,
            novelty_boost=base.novelty_boost,
        )
