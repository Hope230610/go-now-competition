"""CapabilityResolver — translates governance risk into runtime permissions.

Pure computation module. No DB access. Stateless.

Maps RiskProfile + GovernanceAction → CapabilityPermissions
using rule-based resolution.
"""

from __future__ import annotations

import structlog

from app.schemas.governance import (
    Capability,
    CapabilityPermissions,
    GovernanceAction,
    RiskProfile,
)

logger = structlog.get_logger(__name__)

# Thresholds for WARN-level conditional revocation
DEPENDENCY_RISK_THRESHOLD: float = 0.6
MANIPULATION_RISK_THRESHOLD: float = 0.6
VOLATILITY_THRESHOLD: float = 0.7


class CapabilityResolver:
    """Rule-based resolver: RiskProfile → CapabilityPermissions.

    Stateless. No DB access. Deterministic and idempotent.
    """

    def resolve(
        self,
        risk: RiskProfile,
        behavior_state: str = "neutral",
        policy_history: list[str] | None = None,
    ) -> CapabilityPermissions:
        """Resolve governance risk into capability permissions.

        Args:
            risk: RiskProfile from RiskScorer.
            behavior_state: Current user behavior state (for context).
            policy_history: Recent policy history (for context).

        Returns:
            CapabilityPermissions with resolved capabilities.
        """
        action = risk.governance_action

        if action == GovernanceAction.FREEZE:
            return self._resolve_freeze(risk)
        if action == GovernanceAction.REJECT:
            return self._resolve_reject(risk)
        if action == GovernanceAction.WARN:
            return self._resolve_warn(risk)
        # ALLOW
        return self._resolve_allow(risk)

    def _resolve_freeze(self, risk: RiskProfile) -> CapabilityPermissions:
        """FREEZE: revoke all capabilities."""
        caps = CapabilityPermissions.all_enabled().revoke_all(
            reason=f"composite_risk={risk.composite_risk:.4f} >= 0.8 — full adaptation frozen"
        )
        caps.risk_snapshot = risk
        logger.info(
            "capability_resolve_freeze",
            composite_risk=risk.composite_risk,
        )
        return caps

    def _resolve_reject(self, risk: RiskProfile) -> CapabilityPermissions:
        """REJECT: revoke LEARN (cascades to all dependent capabilities)."""
        caps = CapabilityPermissions.all_enabled().revoke(
            Capability.LEARN,
            reason=f"reward rejected by governance (composite_risk={risk.composite_risk:.4f})",
        )
        caps.risk_snapshot = risk
        logger.info(
            "capability_resolve_reject",
            composite_risk=risk.composite_risk,
        )
        return caps

    def _resolve_warn(self, risk: RiskProfile) -> CapabilityPermissions:
        """WARN: conditional revocation based on risk dimensions."""
        caps = CapabilityPermissions.all_enabled()
        reasons: list[str] = []

        if risk.dependency_risk >= DEPENDENCY_RISK_THRESHOLD:
            caps = caps.revoke(
                Capability.WRITE_POLICY,
                reason=f"dependency_risk={risk.dependency_risk:.4f} >= {DEPENDENCY_RISK_THRESHOLD}",
            )
            reasons.append(f"dependency_risk={risk.dependency_risk:.2f}")

        if risk.manipulation_risk >= MANIPULATION_RISK_THRESHOLD:
            caps = caps.revoke(
                Capability.EXPERIMENT,
                reason=f"manipulation_risk={risk.manipulation_risk:.4f} >= {MANIPULATION_RISK_THRESHOLD}",
            )
            reasons.append(f"manipulation_risk={risk.manipulation_risk:.2f}")

        if risk.emotional_volatility >= VOLATILITY_THRESHOLD:
            caps = caps.revoke(
                Capability.LEARN,
                reason=f"emotional_volatility={risk.emotional_volatility:.4f} >= {VOLATILITY_THRESHOLD}",
            )
            reasons.append(f"emotional_volatility={risk.emotional_volatility:.2f}")

        if reasons:
            caps.reason = f"WARN: {', '.join(reasons)}"
        caps.risk_snapshot = risk

        logger.info(
            "capability_resolve_warn",
            dependency_risk=risk.dependency_risk,
            manipulation_risk=risk.manipulation_risk,
            volatility=risk.emotional_volatility,
            capabilities=caps.to_dict(),
        )
        return caps

    def _resolve_allow(self, risk: RiskProfile) -> CapabilityPermissions:
        """ALLOW: all capabilities enabled."""
        caps = CapabilityPermissions.all_enabled()
        caps.reason = "ALLOW: all capabilities enabled"
        caps.risk_snapshot = risk
        return caps
