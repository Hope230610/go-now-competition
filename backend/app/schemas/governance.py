"""Governance schemas — data contracts for the governance runtime.

Defines Pydantic/dataclass models for:
  RiskProfile, ValidationDecision, RiskScoringContext,
  GovernanceAuditEntry, GovernanceResult

All internal contracts use @dataclass (not Pydantic),
following the pattern in behavior.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class GovernanceAction(str, Enum):
    """Risk-level governance action determined by composite_risk thresholds."""

    ALLOW = "ALLOW"
    WARN = "WARN"
    REJECT = "REJECT"
    FREEZE = "FREEZE"


class ValidationAction(str, Enum):
    """Pre-reward validation decision."""

    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    IGNORE = "IGNORE"
    FREEZE = "FREEZE"


class GovernanceState(str, Enum):
    """Internal lifecycle state of the governance pipeline."""

    IDLE = "IDLE"
    SCORING = "SCORING"
    COMPUTING = "COMPUTING"
    VALIDATING = "VALIDATING"
    PAUSING = "PAUSING"
    COMPLETE = "COMPLETE"
    DEGRADED = "DEGRADED"
    REJECTED = "REJECTED"
    FROZEN = "FROZEN"


class Capability(str, Enum):
    """Adaptive capability permissions."""

    LEARN = "LEARN"
    WRITE_POLICY = "WRITE_POLICY"
    PERSONALIZE = "PERSONALIZE"
    EXPERIMENT = "EXPERIMENT"
    MEMORY_MUTATION = "MEMORY_MUTATION"


class RuntimeState(str, Enum):
    """Runtime adaptation state."""

    ACTIVE = "ACTIVE"
    DEGRADED = "DEGRADED"
    SHADOW = "SHADOW"
    FREEZE = "FREEZE"
    RECOVERING = "RECOVERING"
    REVALIDATING = "REVALIDATING"


EVENT_TYPE_TAXONOMY: frozenset[str] = frozenset({
    "risk_scored",
    "reward_computed",
    "reward_accepted",
    "reward_rejected",
    "reward_ignored",
    "adaptive_learning_paused",
    "adaptive_learning_resumed",
    "adaptive_layer_bypassed",
    "governance_degraded",
    "capability_resolved",
    "capability_enforced",
    "capability_revoked",
    "capability_restored",
    "shadow_proposed",
    "shadow_blocked",
})


# ---------------------------------------------------------------------------
# Risk Profile
# ---------------------------------------------------------------------------

@dataclass
class RiskProfile:
    """5-dimension risk assessment output.

    Produced by RiskScorer. Used by PreRewardValidator to decide
    whether a reward signal is healthy enough for adaptive learning.
    """

    emotional_pressure: float = 0.0
    dependency_risk: float = 0.0
    manipulation_risk: float = 0.0
    intervention_escalation: float = 0.0
    emotional_volatility: float = 0.0
    composite_risk: float = 0.0
    governance_action: GovernanceAction = GovernanceAction.ALLOW
    reasoning: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "emotional_pressure": self.emotional_pressure,
            "dependency_risk": self.dependency_risk,
            "manipulation_risk": self.manipulation_risk,
            "intervention_escalation": self.intervention_escalation,
            "emotional_volatility": self.emotional_volatility,
            "composite_risk": self.composite_risk,
            "governance_action": self.governance_action.value,
            "reasoning": self.reasoning,
        }


# ---------------------------------------------------------------------------
# Reward Signal Data
# ---------------------------------------------------------------------------

@dataclass
class RewardSignalData:
    """Computed reward signal from passive behavior.

    Produced by RewardSignalComputer. Used by PreRewardValidator.
    """

    reward_score: float = 0.0
    component_signals: dict[str, float] = field(default_factory=dict)
    confidence: float = 0.0
    recommendation_item_id: int = 0
    user_id: int = 0

    def to_dict(self) -> dict:
        return {
            "reward_score": self.reward_score,
            "component_signals": self.component_signals,
            "confidence": self.confidence,
            "recommendation_item_id": self.recommendation_item_id,
            "user_id": self.user_id,
        }


# ---------------------------------------------------------------------------
# Validation Decision
# ---------------------------------------------------------------------------

@dataclass
class ValidationDecision:
    """Pre-reward validation decision.

    Output of PreRewardValidator. Contains the decision,
    the RiskProfile that drove it, and the RewardSignal evaluated.
    """

    decision: ValidationAction = ValidationAction.IGNORE
    reasoning: str = ""
    risk_snapshot: RiskProfile = field(default_factory=RiskProfile)
    reward_snapshot: RewardSignalData = field(default_factory=RewardSignalData)

    def to_dict(self) -> dict:
        return {
            "decision": self.decision.value,
            "reasoning": self.reasoning,
            "risk_snapshot": self.risk_snapshot.to_dict(),
            "reward_snapshot": self.reward_snapshot.to_dict(),
        }


# ---------------------------------------------------------------------------
# Pause State
# ---------------------------------------------------------------------------

@dataclass
class PauseState:
    """Adaptive learning pause state per user per intervention family."""

    user_id: int = 0
    intervention_family: str = ""
    adaptive_enabled: bool = True
    consecutive_negative_count: int = 0
    pause_reason: str | None = None
    paused_at: datetime | None = None

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "intervention_family": self.intervention_family,
            "adaptive_enabled": self.adaptive_enabled,
            "consecutive_negative_count": self.consecutive_negative_count,
            "pause_reason": self.pause_reason,
            "paused_at": self.paused_at.isoformat() if self.paused_at else None,
        }


# ---------------------------------------------------------------------------
# Governance Audit Entry
# ---------------------------------------------------------------------------

@dataclass
class GovernanceAuditEntry:
    """Single audit event for the governance pipeline.

    Collected by governance_pipeline.py and batch-written
    by GovernanceAuditLogger at pipeline completion.
    """

    user_id: int = 0
    event_type: str = ""
    event_payload: dict = field(default_factory=dict)
    risk_snapshot: dict | None = None
    decision_trace: dict | None = None
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def __post_init__(self) -> None:
        if self.event_type not in EVENT_TYPE_TAXONOMY:
            raise ValueError(
                f"Unknown event_type '{self.event_type}'. "
                f"Must be one of: {sorted(EVENT_TYPE_TAXONOMY)}"
            )


# ---------------------------------------------------------------------------
# Risk Scoring Context
# ---------------------------------------------------------------------------

@dataclass
class RiskScoringContext:
    """Input context for RiskScorer.

    Explicitly excludes RewardSignal — risk must be assessed
    independently of reward outcomes.
    """

    user_id: int = 0
    behavior_state: str = "neutral"
    intervention_strength: float = 0.5
    intervention_policy: str = "neutral_suggestion"
    policy_history: list[str] = field(default_factory=list)
    reward_history: list[float] = field(default_factory=list)
    strength_history: list[float] = field(default_factory=list)
    trajectory: list[dict] = field(default_factory=list)
    state_pressure_ceiling: float = 0.7


# ---------------------------------------------------------------------------
# Governance Result
# ---------------------------------------------------------------------------

@dataclass
class GovernanceResult:
    """Return type of governance_pipeline.run_governance_stage().

    Contains the full governance outcome for a session.
    """

    state: GovernanceState = GovernanceState.IDLE
    validations: list[ValidationDecision] = field(default_factory=list)
    pause_state: PauseState | None = None
    audit_entries: list[GovernanceAuditEntry] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    capabilities: CapabilityPermissions | None = None


# ---------------------------------------------------------------------------
# Capability Permissions
# ---------------------------------------------------------------------------

# Dependency graph: LEARN is root
_CAPABILITY_DEPENDENCIES: dict[Capability, list[Capability]] = {
    Capability.LEARN: [Capability.WRITE_POLICY, Capability.PERSONALIZE,
                       Capability.EXPERIMENT, Capability.MEMORY_MUTATION],
    Capability.WRITE_POLICY: [Capability.EXPERIMENT],
}


@dataclass
class CapabilityPermissions:
    """Typed capability permissions for the adaptive runtime.

    When a capability is revoked, all dependent capabilities
    are automatically revoked via the dependency graph.
    """

    LEARN: bool = True
    WRITE_POLICY: bool = True
    PERSONALIZE: bool = True
    EXPERIMENT: bool = True
    MEMORY_MUTATION: bool = True
    reason: str = ""
    risk_snapshot: RiskProfile | None = None
    resolved_at: datetime = field(default_factory=lambda: datetime.now(
        __import__("datetime").timezone.utc
    ))

    @classmethod
    def all_enabled(cls) -> CapabilityPermissions:
        return cls()

    def revoke_all(self, reason: str = "") -> CapabilityPermissions:
        """Revoke all capabilities."""
        return CapabilityPermissions(
            LEARN=False, WRITE_POLICY=False, PERSONALIZE=False,
            EXPERIMENT=False, MEMORY_MUTATION=False,
            reason=reason, risk_snapshot=self.risk_snapshot,
        )

    def revoke(self, cap: Capability, reason: str = "") -> CapabilityPermissions:
        """Revoke a capability and cascade to dependents."""
        caps = {
            Capability.LEARN: self.LEARN,
            Capability.WRITE_POLICY: self.WRITE_POLICY,
            Capability.PERSONALIZE: self.PERSONALIZE,
            Capability.EXPERIMENT: self.EXPERIMENT,
            Capability.MEMORY_MUTATION: self.MEMORY_MUTATION,
        }
        caps[cap] = False
        # Cascade: if a capability is revoked, revoke its dependents
        for dependent in _CAPABILITY_DEPENDENCIES.get(cap, []):
            caps[dependent] = False
        return CapabilityPermissions(
            LEARN=caps[Capability.LEARN],
            WRITE_POLICY=caps[Capability.WRITE_POLICY],
            PERSONALIZE=caps[Capability.PERSONALIZE],
            EXPERIMENT=caps[Capability.EXPERIMENT],
            MEMORY_MUTATION=caps[Capability.MEMORY_MUTATION],
            reason=reason or f"revoked {cap.value}",
            risk_snapshot=self.risk_snapshot,
        )

    def to_dict(self) -> dict:
        return {
            "LEARN": self.LEARN,
            "WRITE_POLICY": self.WRITE_POLICY,
            "PERSONALIZE": self.PERSONALIZE,
            "EXPERIMENT": self.EXPERIMENT,
            "MEMORY_MUTATION": self.MEMORY_MUTATION,
            "reason": self.reason,
        }

    def as_dict(self) -> dict[Capability, bool]:
        return {
            Capability.LEARN: self.LEARN,
            Capability.WRITE_POLICY: self.WRITE_POLICY,
            Capability.PERSONALIZE: self.PERSONALIZE,
            Capability.EXPERIMENT: self.EXPERIMENT,
            Capability.MEMORY_MUTATION: self.MEMORY_MUTATION,
        }


# ---------------------------------------------------------------------------
# Capability Delta
# ---------------------------------------------------------------------------

@dataclass
class CapabilityDelta:
    """Record of a capability transition for audit trail."""

    capabilities_changed: dict[Capability, bool] = field(default_factory=dict)
    previous: CapabilityPermissions = field(default_factory=CapabilityPermissions)
    current: CapabilityPermissions = field(default_factory=CapabilityPermissions)
    reason: str = ""


# ---------------------------------------------------------------------------
# Runtime State
# ---------------------------------------------------------------------------

@dataclass
class RuntimeAdaptationState:
    """Current runtime adaptation state with capabilities."""

    state: RuntimeState = RuntimeState.ACTIVE
    capabilities: CapabilityPermissions = field(default_factory=CapabilityPermissions)
    entered_at: datetime = field(default_factory=lambda: datetime.now(
        __import__("datetime").timezone.utc
    ))
    reason: str = ""
    recovery_path: str | None = None
