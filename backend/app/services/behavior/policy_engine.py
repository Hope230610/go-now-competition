"""PolicyEngine — selects intervention policy based on behavior state + probability.

Priority:
  1. Experiment override (variant → forced policy)
  2. Consecutive empathy_only check (safety valve)
  3. Rule-based mapping (behavior_state + p_go_out → policy)
  4. Fallback: neutral_suggestion
"""

from __future__ import annotations

import structlog

from app.schemas.behavior import BehaviorProbability, PolicyDecision
from app.services.behavior.policy_registry import (
    DEFAULT_POLICY,
    MAX_CONSECUTIVE_EMPATHY_ONLY,
    STATE_POLICY_RULES,
    STATE_PRESSURE_CEILING,
    get_policy,
)

logger = structlog.get_logger(__name__)


def _recent_policies(trajectory: list[dict] | None, n: int = 3) -> list[str]:
    """Extract the last n policy names from trajectory."""
    if not trajectory:
        return []
    policies = [
        entry.get("policy", "") for entry in trajectory[-n:]
    ]
    return [p for p in policies if p]


def _is_consecutive_empathy(trajectory: list[dict] | None) -> bool:
    """Check if the last N sessions were all empathy_only."""
    recent = _recent_policies(trajectory, MAX_CONSECUTIVE_EMPATHY_ONLY)
    return (
        len(recent) >= MAX_CONSECUTIVE_EMPATHY_ONLY
        and all(p == "empathy_only" for p in recent)
    )


def _match_state_rule(
    behavior_state: str | None,
    p_go_out: float,
) -> str | None:
    """Find the first matching state→policy rule."""
    state = behavior_state or "resistant"  # cold-start default

    for rule_state, p_min, p_max, policy in STATE_POLICY_RULES:
        if rule_state != state:
            continue
        if p_min is not None and p_go_out < p_min:
            continue
        if p_max is not None and p_go_out >= p_max:
            continue
        return policy

    return None


def select_policy(
    *,
    probability: BehaviorProbability,
    behavior_state: str | None,
    momentum: float = 0.0,
    trajectory: list[dict] | None = None,
    experiment_variant: str | None = None,
    experiment_policy_override: str | None = None,
    emotion_valence: float = 0.0,
    intervention_type_success: dict[str, float] | None = None,
    behavioral_level: int | None = None,
) -> PolicyDecision:
    """Select intervention policy for the current session.

    Pure function — no side effects.

    Args:
        probability: BehaviorProbability from estimator
        behavior_state: current state label (frozen/resistant/etc.)
        momentum: momentum value (-1.0 to 1.0)
        trajectory: recent trajectory entries (each dict has 'policy' key)
        experiment_variant: variant name if user is in an experiment
        experiment_policy_override: forced policy from experiment
        emotion_valence: emotion valence (-1.0 to 1.0)
    """
    reasoning_parts: list[str] = []

    # --- Priority 1: Experiment override ---
    if experiment_policy_override:
        policy_def = get_policy(experiment_policy_override)
        return PolicyDecision(
            policy=experiment_policy_override,
            strength=policy_def.default_strength,
            reasoning=f"Experiment override ({experiment_variant}): {experiment_policy_override}",
            policy_source="experiment",
        )

    # --- Priority 1.5: Behavioral level override ---
    if behavioral_level is not None and behavioral_level == 0:
        # Frozen state forces empathy — no action pressure
        policy_def = get_policy("empathy_only")
        return PolicyDecision(
            policy="empathy_only",
            strength=policy_def.default_strength,
            reasoning=f"Behavioral level 0 (Frozen) → forcing empathy_only",
            policy_source="behavioral_level",
        )

    # --- Priority 2: Consecutive empathy_only safety valve ---
    if _is_consecutive_empathy(trajectory):
        reasoning_parts.append(
            f"Consecutive empathy_only ({MAX_CONSECUTIVE_EMPATHY_ONLY}x) → forcing neutral"
        )
        policy_def = get_policy(DEFAULT_POLICY)
        return PolicyDecision(
            policy=DEFAULT_POLICY,
            strength=policy_def.default_strength,
            reasoning="; ".join(reasoning_parts),
            policy_source="rule",
        )

    # --- Priority 3: Rule-based mapping ---
    matched = _match_state_rule(behavior_state, probability.p_go_out)

    if matched:
        # Check intervention_type_success: deprioritize policies with very low success
        # Don't deprioritize empathy_only for frozen users (it's the only safe option)
        if (
            intervention_type_success
            and matched in intervention_type_success
            and matched != "empathy_only"
        ):
            success_rate = intervention_type_success[matched]
            if success_rate < 0.15:
                reasoning_parts.append(
                    f"Policy '{matched}' has low success rate ({success_rate:.0%}) → falling back to {DEFAULT_POLICY}"
                )
                matched = DEFAULT_POLICY

        policy_def = get_policy(matched)
        reasoning_parts.append(
            f"State={behavior_state}, p_go={probability.p_go_out:.2f} → {matched}"
        )

        # Adjust strength based on momentum
        adjusted_strength = policy_def.default_strength
        if momentum > 0.3:
            adjusted_strength = min(0.9, adjusted_strength + 0.1)
            reasoning_parts.append(f"momentum={momentum:.2f} ↑ → strength +0.1")
        elif momentum < -0.3:
            adjusted_strength = max(0.2, adjusted_strength - 0.1)
            reasoning_parts.append(f"momentum={momentum:.2f} ↓ → strength -0.1")

        return PolicyDecision(
            policy=matched,
            strength=round(adjusted_strength, 2),
            reasoning="; ".join(reasoning_parts),
            policy_source="rule",
        )

    # --- Priority 4: Fallback ---
    policy_def = get_policy(DEFAULT_POLICY)
    return PolicyDecision(
        policy=DEFAULT_POLICY,
        strength=policy_def.default_strength,
        reasoning=f"No rule matched (state={behavior_state}, p_go={probability.p_go_out:.2f}) → default {DEFAULT_POLICY}",
        policy_source="rule",
    )


# ---------------------------------------------------------------------------
# Adaptive Policy Engine (P3.2)
# ---------------------------------------------------------------------------

# Confidence threshold for preference signals
_SIGNAL_THRESHOLD = 0.3


class AdaptivePolicyEngine:
    """Extends policy selection with preference signal awareness.

    Augments the base select_policy() with preference signals when available.
    Falls back to base rules when no signals are above threshold.

    Governance: cold start preserves current intervention behavior.
    Policy adjustments are preference-informed, not manipulative.
    """

    def __init__(self, preference_profile=None, capabilities=None):
        self._profile = preference_profile
        self._capabilities = capabilities

    def _get_signal(self, key: str) -> tuple[float, float]:
        """Get (value, confidence) for a signal. Returns (0.0, 0.0) if not found."""
        if self._profile is None:
            return 0.0, 0.0
        for s in self._profile.signals:
            if s.signal_key == key:
                return s.value, s.confidence
        return 0.0, 0.0

    def _has_signal_above(self, key: str, min_value: float = 0.0) -> bool:
        """Check if a signal exists above threshold and value."""
        value, conf = self._get_signal(key)
        return conf >= _SIGNAL_THRESHOLD and value >= min_value

    def select_policy(
        self,
        *,
        probability: BehaviorProbability,
        behavior_state: str | None,
        momentum: float = 0.0,
        trajectory: list[dict] | None = None,
        experiment_variant: str | None = None,
        experiment_policy_override: str | None = None,
        emotion_valence: float = 0.0,
        intervention_type_success: dict[str, float] | None = None,
        behavioral_level: int | None = None,
    ) -> PolicyDecision:
        """Select policy with preference-informed adjustments.

        Delegates to base select_policy first, then applies
        preference-driven overrides where appropriate.
        Governance: blocks adaptive overrides when WRITE_POLICY is revoked.
        """
        # Get base decision
        base_decision = select_policy(
            probability=probability,
            behavior_state=behavior_state,
            momentum=momentum,
            trajectory=trajectory,
            experiment_variant=experiment_variant,
            experiment_policy_override=experiment_policy_override,
            emotion_valence=emotion_valence,
            intervention_type_success=intervention_type_success,
            behavioral_level=behavioral_level,
        )

        # P3-C: Governance capability gate — WRITE_POLICY revoked
        if self._capabilities is not None and not self._capabilities.WRITE_POLICY:
            return base_decision

        # No preference signals → return base decision unchanged
        if self._profile is None or not self._profile.signals:
            return base_decision

        # Apply preference-driven policy adjustments
        adjusted = self._adjust_policy(base_decision, behavior_state)
        return adjusted

    def _adjust_policy(
        self,
        base: PolicyDecision,
        behavior_state: str | None,
    ) -> PolicyDecision:
        """Apply preference-driven policy adjustments to base decision."""
        reasoning_parts = [base.reasoning]
        new_policy = base.policy
        new_strength = base.strength

        # High hesitation + choice overload → prefer reduce_density
        hes_val, hes_conf = self._get_signal("hesitation_tendency")
        ol_val, ol_conf = self._get_signal("choice_overload_sensitivity")
        if (
            hes_conf >= _SIGNAL_THRESHOLD
            and ol_conf >= _SIGNAL_THRESHOLD
            and hes_val > 0.6
            and ol_val > 0.6
        ):
            if new_policy not in ("empathy_only", "reduce_density"):
                new_policy = "reduce_density"
                reasoning_parts.append(
                    f"Preference: hesitation={hes_val:.2f} + overload={ol_val:.2f} → reduce_density"
                )

        # Solitude recovery + frozen → prefer empathy_only
        sol_val, sol_conf = self._get_signal("solitude_recovery")
        if (
            sol_conf >= _SIGNAL_THRESHOLD
            and sol_val > 0.5
            and behavior_state == "frozen"
        ):
            if new_policy not in ("empathy_only",):
                new_policy = "empathy_only"
                new_strength = max(0.2, new_strength - 0.1)
                reasoning_parts.append(
                    f"Preference: solitude_recovery={sol_val:.2f} + frozen → empathy_only, strength -0.1"
                )

        if new_policy == base.policy and new_strength == base.strength:
            return base

        policy_def = get_policy(new_policy)
        return PolicyDecision(
            policy=new_policy,
            strength=round(new_strength, 2),
            reasoning="; ".join(reasoning_parts),
            policy_source="adaptive",
        )
