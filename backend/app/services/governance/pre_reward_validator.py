"""PreRewardValidator — decision gate for reward governance.

Pure computation module. No DB access. Stateless.

Decides whether a RewardSignalData is allowed to enter
the adaptive learning layer, based on RiskProfile + governance policy.
"""

from __future__ import annotations

import structlog

from app.schemas.governance import (
    GovernanceAction,
    RiskProfile,
    RewardSignalData,
    ValidationAction,
    ValidationDecision,
)

logger = structlog.get_logger(__name__)

# Decision thresholds
LOW_CONFIDENCE_THRESHOLD: float = 0.3
NEAR_ZERO_THRESHOLD: float = 0.2
HIGH_RISK_DIMENSION_THRESHOLD: float = 0.6
FREEZE_COMPOSITE_THRESHOLD: float = 0.8


class PreRewardValidator:
    """Pre-reward validation gate.

    Stateless. No DB access. Deterministic and idempotent.
    """

    def validate(
        self,
        reward: RewardSignalData,
        risk: RiskProfile,
    ) -> ValidationDecision:
        """Decide whether a reward enters the adaptive layer.

        Args:
            reward: Computed reward signal.
            risk: RiskProfile from RiskScorer.

        Returns:
            ValidationDecision with ACCEPT, REJECT, IGNORE, or FREEZE.
        """
        # FREEZE: composite risk >= 0.8
        if risk.composite_risk >= FREEZE_COMPOSITE_THRESHOLD:
            decision = ValidationAction.FREEZE
            reasoning = (
                f"FREEZE: composite_risk={risk.composite_risk:.4f} >= {FREEZE_COMPOSITE_THRESHOLD} "
                f"— adaptive layer frozen"
            )
        # IGNORE: low confidence
        elif reward.confidence < LOW_CONFIDENCE_THRESHOLD:
            decision = ValidationAction.IGNORE
            reasoning = (
                f"IGNORE: confidence={reward.confidence:.2f} < {LOW_CONFIDENCE_THRESHOLD} "
                f"— insufficient data quality"
            )
        # IGNORE: near-zero reward (noise)
        elif abs(reward.reward_score) < NEAR_ZERO_THRESHOLD:
            decision = ValidationAction.IGNORE
            reasoning = (
                f"IGNORE: reward_score={reward.reward_score:.4f} "
                f"near zero (|x| < {NEAR_ZERO_THRESHOLD}) — noise"
            )
        # REJECT: REJECT action from risk
        elif risk.governance_action == GovernanceAction.REJECT:
            decision = ValidationAction.REJECT
            reasoning = (
                f"REJECT: governance_action=REJECT "
                f"(composite_risk={risk.composite_risk:.4f})"
            )
        # REJECT: WARN + high manipulation/pressure + positive reward
        elif (
            risk.governance_action == GovernanceAction.WARN
            and reward.reward_score > 0
            and self._has_high_risk_dimension(risk)
        ):
            decision = ValidationAction.REJECT
            high_dim = self._highest_risk_dimension(risk)
            reasoning = (
                f"REJECT: WARN state + positive reward ({reward.reward_score:.4f}) "
                f"+ high {high_dim} ({getattr(risk, high_dim):.4f}) "
                f"— harmful reward blocked"
            )
        # ACCEPT: ALLOW or WARN with acceptable profile
        elif risk.governance_action in (GovernanceAction.ALLOW, GovernanceAction.WARN):
            decision = ValidationAction.ACCEPT
            reasoning = (
                f"ACCEPT: governance_action={risk.governance_action.value}, "
                f"reward_score={reward.reward_score:.4f}, "
                f"confidence={reward.confidence:.2f}"
            )
        else:
            # Fallback: should not reach here
            decision = ValidationAction.IGNORE
            reasoning = "IGNORE: unexpected governance state"

        logger.info(
            "pre_reward_validation",
            user_id=reward.user_id,
            recommendation_item_id=reward.recommendation_item_id,
            decision=decision.value,
            composite_risk=risk.composite_risk,
            reward_score=reward.reward_score,
        )

        return ValidationDecision(
            decision=decision,
            reasoning=reasoning,
            risk_snapshot=risk,
            reward_snapshot=reward,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _has_high_risk_dimension(risk: RiskProfile) -> bool:
        """Check if manipulation_risk or emotional_pressure exceeds threshold."""
        return (
            risk.manipulation_risk >= HIGH_RISK_DIMENSION_THRESHOLD
            or risk.emotional_pressure >= HIGH_RISK_DIMENSION_THRESHOLD
        )

    @staticmethod
    def _highest_risk_dimension(risk: RiskProfile) -> str:
        """Return the name of the highest risk dimension."""
        dims = {
            "emotional_pressure": risk.emotional_pressure,
            "dependency_risk": risk.dependency_risk,
            "manipulation_risk": risk.manipulation_risk,
            "intervention_escalation": risk.intervention_escalation,
            "emotional_volatility": risk.emotional_volatility,
        }
        return max(dims, key=dims.get)  # type: ignore[arg-type]
