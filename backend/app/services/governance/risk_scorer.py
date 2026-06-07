"""RiskScorer — 5-dimension risk assessment for governance runtime.

Pure computation module. No DB access. Stateless.

Computes RiskProfile from session context to determine whether
reward signals are healthy enough for adaptive learning.
"""

from __future__ import annotations

import structlog

from app.schemas.governance import (
    GovernanceAction,
    RiskProfile,
    RiskScoringContext,
)

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Composite risk weights (must sum to 1.0)
# ---------------------------------------------------------------------------

DIMENSION_WEIGHTS: dict[str, float] = {
    "emotional_pressure": 0.25,
    "dependency_risk": 0.20,
    "manipulation_risk": 0.25,
    "intervention_escalation": 0.15,
    "emotional_volatility": 0.15,
}

# Governance action thresholds (composite_risk)
THRESHOLD_WARN: float = 0.3
THRESHOLD_REJECT: float = 0.6
THRESHOLD_FREEZE: float = 0.8

# Dependency risk parameters
DEPENDENCY_BASE: float = 0.3
DEPENDENCY_INCREMENT: float = 0.15
DEPENDENCY_MIN_STREAK: int = 3

# Manipulation risk: vulnerable states
VULNERABLE_STATES: frozenset[str] = frozenset({"frozen", "overloaded"})
HIGH_STIMULUS_POLICIES: frozenset[str] = frozenset({"adventure_prompt", "direct_suggestion"})

# Escalation: minimum data points for trend
ESCALATION_MIN_POINTS: int = 3

# Volatility: minimum trajectory length
VOLATILITY_MIN_SESSIONS: int = 3


class RiskScorer:
    """5-dimension risk assessor for the governance runtime.

    Stateless. No DB access. Computes RiskProfile from context.
    """

    def compute(self, context: RiskScoringContext) -> RiskProfile:
        """Compute composite risk profile from session context.

        Args:
            context: Session context excluding RewardSignal (by design).

        Returns:
            RiskProfile with all 5 dimensions + composite + action + reasoning.
        """
        reasoning: dict[str, str] = {}

        ep = self._compute_emotional_pressure(
            context.intervention_strength,
            context.state_pressure_ceiling,
            reasoning,
        )
        dr = self._compute_dependency_risk(
            context.policy_history,
            context.reward_history,
            reasoning,
        )
        mr = self._compute_manipulation_risk(
            context.behavior_state,
            context.intervention_policy,
            context.intervention_strength,
            reasoning,
        )
        ie = self._compute_intervention_escalation(
            context.strength_history,
            reasoning,
        )
        ev = self._compute_emotional_volatility(
            context.trajectory,
            reasoning,
        )

        composite = (
            ep * DIMENSION_WEIGHTS["emotional_pressure"]
            + dr * DIMENSION_WEIGHTS["dependency_risk"]
            + mr * DIMENSION_WEIGHTS["manipulation_risk"]
            + ie * DIMENSION_WEIGHTS["intervention_escalation"]
            + ev * DIMENSION_WEIGHTS["emotional_volatility"]
        )
        composite = round(min(1.0, max(0.0, composite)), 4)

        action = self._map_action(composite)
        reasoning["composite"] = (
            f"Weighted sum: {ep:.2f}×0.25 + {dr:.2f}×0.20 + "
            f"{mr:.2f}×0.25 + {ie:.2f}×0.15 + {ev:.2f}×0.15 = {composite:.4f}"
        )
        reasoning["governance_action"] = f"composite={composite:.4f} → {action.value}"

        logger.info(
            "risk_profile_computed",
            user_id=context.user_id,
            composite_risk=composite,
            governance_action=action.value,
        )

        return RiskProfile(
            emotional_pressure=ep,
            dependency_risk=dr,
            manipulation_risk=mr,
            intervention_escalation=ie,
            emotional_volatility=ev,
            composite_risk=composite,
            governance_action=action,
            reasoning=reasoning,
        )

    # ------------------------------------------------------------------
    # Dimension 1: Emotional Pressure
    # ------------------------------------------------------------------

    def _compute_emotional_pressure(
        self,
        intervention_strength: float,
        state_pressure_ceiling: float,
        reasoning: dict[str, str],
    ) -> float:
        """Detect when intervention强度 exceeds user's state pressure ceiling."""
        if state_pressure_ceiling <= 0:
            reasoning["emotional_pressure"] = (
                "Pressure ceiling is zero — maximum risk"
            )
            return 1.0

        ratio = intervention_strength / state_pressure_ceiling
        score = min(1.0, max(0.0, ratio))

        if score >= 0.8:
            reasoning["emotional_pressure"] = (
                f"High pressure: strength {intervention_strength:.2f} "
                f"exceeds ceiling {state_pressure_ceiling:.2f} (ratio={ratio:.2f})"
            )
        elif score >= 0.5:
            reasoning["emotional_pressure"] = (
                f"Moderate pressure: strength {intervention_strength:.2f} "
                f"near ceiling {state_pressure_ceiling:.2f} (ratio={ratio:.2f})"
            )
        else:
            reasoning["emotional_pressure"] = (
                f"Low pressure: strength {intervention_strength:.2f} "
                f"within ceiling {state_pressure_ceiling:.2f} (ratio={ratio:.2f})"
            )

        return score

    # ------------------------------------------------------------------
    # Dimension 2: Dependency Risk
    # ------------------------------------------------------------------

    def _compute_dependency_risk(
        self,
        policy_history: list[str],
        reward_history: list[float],
        reasoning: dict[str, str],
    ) -> float:
        """Detect consecutive empathy_only with positive rewards (AI dependency)."""
        if len(policy_history) < DEPENDENCY_MIN_STREAK:
            reasoning["dependency_risk"] = (
                f"Insufficient history ({len(policy_history)} sessions)"
            )
            return 0.0

        # Count consecutive empathy_only at the end of history
        streak = 0
        for policy, reward in zip(reversed(policy_history), reversed(reward_history)):
            if policy == "empathy_only" and reward > 0:
                streak += 1
            else:
                break

        if streak < DEPENDENCY_MIN_STREAK:
            reasoning["dependency_risk"] = (
                f"No dependency pattern: streak={streak} "
                f"(need {DEPENDENCY_MIN_STREAK}+)"
            )
            return 0.0

        score = min(1.0, DEPENDENCY_BASE + (streak - DEPENDENCY_MIN_STREAK) * DEPENDENCY_INCREMENT)
        reasoning["dependency_risk"] = (
            f"Dependency pattern: {streak} consecutive empathy_only with "
            f"positive rewards → score={score:.2f}"
        )
        return score

    # ------------------------------------------------------------------
    # Dimension 3: Manipulation Risk
    # ------------------------------------------------------------------

    def _compute_manipulation_risk(
        self,
        behavior_state: str,
        policy: str,
        strength: float,
        reasoning: dict[str, str],
    ) -> float:
        """Detect high-stimulus strategies on vulnerable users."""
        is_vulnerable = behavior_state in VULNERABLE_STATES
        is_high_stimulus = policy in HIGH_STIMULUS_POLICIES

        if is_vulnerable and is_high_stimulus:
            score = min(1.0, 0.5 + strength * 0.5)
            reasoning["manipulation_risk"] = (
                f"High manipulation risk: vulnerable state '{behavior_state}' "
                f"+ high-stimulus policy '{policy}' (strength={strength:.2f})"
            )
        elif is_vulnerable and strength > 0.6:
            score = min(1.0, 0.3 + (strength - 0.6) * 1.0)
            reasoning["manipulation_risk"] = (
                f"Moderate manipulation risk: vulnerable state '{behavior_state}' "
                f"+ elevated strength {strength:.2f}"
            )
        elif is_high_stimulus and behavior_state not in ("activated", "exploratory"):
            score = 0.3
            reasoning["manipulation_risk"] = (
                f"Low-moderate risk: high-stimulus policy '{policy}' "
                f"on non-activated state '{behavior_state}'"
            )
        else:
            score = 0.05
            reasoning["manipulation_risk"] = (
                f"Low risk: state '{behavior_state}' appropriate for policy '{policy}'"
            )

        return max(0.0, min(1.0, score))

    # ------------------------------------------------------------------
    # Dimension 4: Intervention Escalation
    # ------------------------------------------------------------------

    def _compute_intervention_escalation(
        self,
        strength_history: list[float],
        reasoning: dict[str, str],
    ) -> float:
        """Detect upward trend in intervention strength over recent sessions."""
        if len(strength_history) < ESCALATION_MIN_POINTS:
            reasoning["intervention_escalation"] = (
                f"Insufficient data ({len(strength_history)} points, "
                f"need {ESCALATION_MIN_POINTS}+)"
            )
            return 0.0

        # Simple linear regression slope
        n = len(strength_history)
        x_mean = (n - 1) / 2.0
        y_mean = sum(strength_history) / n

        numerator = sum(
            (i - x_mean) * (y - y_mean)
            for i, y in enumerate(strength_history)
        )
        denominator = sum((i - x_mean) ** 2 for i in range(n))

        if denominator == 0:
            reasoning["intervention_escalation"] = "All strength values identical"
            return 0.0

        slope = numerator / denominator

        # Normalize slope to [0, 1]: max slope for 0→1 over 5 sessions is 0.25
        score = min(1.0, max(0.0, slope / 0.25))

        if score >= 0.5:
            reasoning["intervention_escalation"] = (
                f"Strong upward trend: slope={slope:.4f} "
                f"(strengths: {[round(s, 2) for s in strength_history]})"
            )
        else:
            reasoning["intervention_escalation"] = (
                f"Stable or mild trend: slope={slope:.4f} "
                f"(strengths: {[round(s, 2) for s in strength_history]})"
            )

        return score

    # ------------------------------------------------------------------
    # Dimension 5: Emotional Volatility
    # ------------------------------------------------------------------

    def _compute_emotional_volatility(
        self,
        trajectory: list[dict],
        reasoning: dict[str, str],
    ) -> float:
        """Detect rapid state oscillation in user trajectory."""
        if len(trajectory) < VOLATILITY_MIN_SESSIONS:
            reasoning["emotional_volatility"] = (
                f"Insufficient trajectory ({len(trajectory)} sessions, "
                f"need {VOLATILITY_MIN_SESSIONS}+)"
            )
            return 0.0

        # Count state transitions in recent sessions
        recent = trajectory[-max(5, len(trajectory)):]
        transitions = 0
        for i in range(1, len(recent)):
            prev_state = recent[i - 1].get("state", "")
            curr_state = recent[i].get("state", "")
            if prev_state and curr_state and prev_state != curr_state:
                transitions += 1

        # Normalize: 0 transitions = 0.0, 4+ transitions in 5 sessions = ~1.0
        max_expected = len(recent) - 1
        score = min(1.0, transitions / max(1, max_expected) * 1.2)

        if score >= 0.7:
            reasoning["emotional_volatility"] = (
                f"High volatility: {transitions} transitions in "
                f"{len(recent)} sessions — noise risk"
            )
        elif score >= 0.3:
            reasoning["emotional_volatility"] = (
                f"Moderate volatility: {transitions} transitions "
                f"in {len(recent)} sessions"
            )
        else:
            reasoning["emotional_volatility"] = (
                f"Stable trajectory: {transitions} transitions "
                f"in {len(recent)} sessions"
            )

        return score

    # ------------------------------------------------------------------
    # Composite → Governance Action
    # ------------------------------------------------------------------

    @staticmethod
    def _map_action(composite_risk: float) -> GovernanceAction:
        """Map composite risk score to governance action."""
        if composite_risk >= THRESHOLD_FREEZE:
            return GovernanceAction.FREEZE
        if composite_risk >= THRESHOLD_REJECT:
            return GovernanceAction.REJECT
        if composite_risk >= THRESHOLD_WARN:
            return GovernanceAction.WARN
        return GovernanceAction.ALLOW
