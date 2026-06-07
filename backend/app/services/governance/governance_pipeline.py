"""GovernancePipeline — orchestrates the governance runtime lifecycle.

Chains: RiskScorer → RewardSignalComputer → PreRewardValidator → AdaptiveLearningPauseGate
with GovernanceAuditLogger collecting audit entries at each step.

Manages the internal lifecycle state machine:
IDLE → SCORING → COMPUTING → VALIDATING → PAUSING → COMPLETE/DEGRADED/REJECTED/FROZEN
"""

from __future__ import annotations

from typing import Any

import structlog

from app.repositories.governance_repository import GovernanceRepository
from app.schemas.governance import (
    CapabilityPermissions,
    GovernanceAuditEntry,
    GovernanceResult,
    GovernanceState,
    PauseState,
    RiskProfile,
    RiskScoringContext,
    RuntimeState,
    ValidationDecision,
)

logger = structlog.get_logger(__name__)


class GovernancePipeline:
    """Orchestrator for the governance runtime.

    Chains pure computation modules with DB-aware modules.
    Manages lifecycle state and collects audit entries.
    """

    def __init__(self, repository: GovernanceRepository) -> None:
        self.repo = repository
        # Lazy imports to avoid circular dependencies
        from app.services.governance.risk_scorer import RiskScorer
        from app.services.governance.reward_signal_computer import RewardSignalComputer
        from app.services.governance.pre_reward_validator import PreRewardValidator
        from app.services.governance.adaptive_pause_gate import AdaptiveLearningPauseGate
        from app.services.governance.audit_logger import GovernanceAuditLogger
        from app.services.governance.capability_resolver import CapabilityResolver

        self._risk_scorer = RiskScorer()
        self._reward_computer = RewardSignalComputer()
        self._validator = PreRewardValidator()
        self._pause_gate = AdaptiveLearningPauseGate(repository)
        self._audit_logger = GovernanceAuditLogger()
        self._capability_resolver = CapabilityResolver()

    def _derive_runtime_state(
        self,
        governance_state: GovernanceState,
        capabilities: CapabilityPermissions,
    ) -> str:
        """Map governance pipeline state to RuntimeState string.

        ACTIVE when governance complete/ALLOW.
        FREEZE when governance FROZEN or all capabilities revoked.
        DEGRADED when governance DEGRADED.
        SHADOW when some capabilities are revoked (partial).
        """
        if governance_state == GovernanceState.FROZEN:
            return RuntimeState.FREEZE.value
        if governance_state == GovernanceState.DEGRADED:
            return RuntimeState.DEGRADED.value
        if not capabilities.LEARN:
            return RuntimeState.FREEZE.value
        if not capabilities.WRITE_POLICY:
            return RuntimeState.SHADOW.value
        return RuntimeState.ACTIVE.value

    async def run_governance_stage(
        self,
        user_id: int,
        risk_context: RiskScoringContext,
        evaluation_records: list[dict[str, Any]],
    ) -> GovernanceResult:
        """Run the full governance pipeline for a session.

        Args:
            user_id: User ID.
            risk_context: Context for RiskScorer (no RewardSignal).
            evaluation_records: List of evaluation dicts with keys:
                recommendation_item_id, hours_since_recommendation,
                emotion_delta, behavioral_completion, stabilization_signal,
                route_clicks, revisits, favorites, dismissals, rapid_closes,
                total_events, policy.

        Returns:
            GovernanceResult with validations, pause state, audit entries.
        """
        state = GovernanceState.IDLE
        audit_entries: list[GovernanceAuditEntry] = []
        validations: list[ValidationDecision] = []
        warnings: list[str] = []
        pause_state: PauseState | None = None

        # ── Step 1: Risk Scoring ──
        state = GovernanceState.SCORING
        try:
            risk_profile = self._risk_scorer.compute(risk_context)
            audit_entries.append(
                self._audit_logger.log_event(
                    user_id=user_id,
                    event_type="risk_scored",
                    event_payload=risk_profile.to_dict(),
                    risk_snapshot=risk_profile.to_dict(),
                )
            )
        except Exception as e:
            logger.warning("risk_scorer_failed", error=str(e))
            risk_profile = RiskProfile()
            warnings.append(f"RiskScorer failed: {e}")
            state = GovernanceState.DEGRADED
            audit_entries.append(
                self._audit_logger.log_event(
                    user_id=user_id,
                    event_type="governance_degraded",
                    event_payload={"error": str(e), "degraded": True},
                )
            )

        # ── Step 2-4: Per-record reward computation + validation ──
        if state != GovernanceState.DEGRADED:
            state = GovernanceState.COMPUTING

        for record in evaluation_records:
            # Reward computation
            from app.services.governance.reward_signal_computer import (
                BehaviorOutcome,
                EvaluationInput,
                SessionTrace,
            )

            evaluation = EvaluationInput(
                recommendation_item_id=record.get("recommendation_item_id", 0),
                user_id=user_id,
                hours_since_recommendation=record.get("hours_since_recommendation", 0),
                valence_at_recommendation=record.get("valence_at_recommendation", 0),
            )
            outcome = BehaviorOutcome(
                emotion_delta=record.get("emotion_delta", 0),
                behavioral_completion=record.get("behavioral_completion", False),
                stabilization_signal=record.get("stabilization_signal", 0.5),
            )
            trace = SessionTrace(
                route_clicks=record.get("route_clicks", 0),
                revisits=record.get("revisits", 0),
                favorites=record.get("favorites", 0),
                dismissals=record.get("dismissals", 0),
                rapid_closes=record.get("rapid_closes", 0),
                total_events=record.get("total_events", 0),
            )

            reward_signal = self._reward_computer.compute(evaluation, outcome, trace)
            audit_entries.append(
                self._audit_logger.log_event(
                    user_id=user_id,
                    event_type="reward_computed",
                    event_payload=reward_signal.to_dict(),
                )
            )

            # Validation
            state = GovernanceState.VALIDATING
            decision = self._validator.validate(reward_signal, risk_profile)
            validations.append(decision)

            # Audit the decision
            event_type_map = {
                "ACCEPT": "reward_accepted",
                "REJECT": "reward_rejected",
                "IGNORE": "reward_ignored",
                "FREEZE": "reward_rejected",
            }
            audit_event = event_type_map.get(decision.decision.value, "reward_ignored")
            audit_entries.append(
                self._audit_logger.log_event(
                    user_id=user_id,
                    event_type=audit_event,
                    event_payload=decision.to_dict(),
                    risk_snapshot=risk_profile.to_dict(),
                    decision_trace={"path": ["risk_scorer", "reward_computer", "validator"]},
                )
            )

            # Pause gate check (only for accepted or rejected rewards)
            if decision.decision.value in ("ACCEPT", "REJECT"):
                state = GovernanceState.PAUSING
                policy = record.get("policy", "neutral_suggestion")
                from app.services.governance.adaptive_pause_gate import get_intervention_family
                family = get_intervention_family(policy)

                pause_state = await self._pause_gate.check_and_update(
                    user_id=user_id,
                    intervention_family=family,
                    reward_score=reward_signal.reward_score,
                )

                if not pause_state.adaptive_enabled:
                    audit_entries.append(
                        self._audit_logger.log_event(
                            user_id=user_id,
                            event_type="adaptive_learning_paused",
                            event_payload=pause_state.to_dict(),
                        )
                    )

        # ── Determine final state ──
        if any(v.decision.value == "FREEZE" for v in validations):
            state = GovernanceState.FROZEN
        elif any(v.decision.value == "REJECT" for v in validations):
            state = GovernanceState.REJECTED
        elif state != GovernanceState.DEGRADED:
            state = GovernanceState.COMPLETE

        # ── Step 5: Capability Resolution ──
        capabilities = self._capability_resolver.resolve(
            risk=risk_profile,
            behavior_state=risk_context.behavior_state,
            policy_history=risk_context.policy_history,
        )
        audit_entries.append(
            self._audit_logger.log_event(
                user_id=user_id,
                event_type="capability_resolved",
                event_payload=capabilities.to_dict(),
                risk_snapshot=risk_profile.to_dict(),
            )
        )

        # ── Step 5.5: Persist capabilities to DB ──
        runtime_state_value = self._derive_runtime_state(state, capabilities)
        try:
            await self.repo.upsert_capability_state(
                user_id=user_id,
                capabilities=capabilities,
                runtime_state=runtime_state_value,
                risk_snapshot=risk_profile.to_dict(),
            )
            audit_entries.append(
                self._audit_logger.log_event(
                    user_id=user_id,
                    event_type="capability_enforced",
                    event_payload={
                        "capabilities": capabilities.to_dict(),
                        "runtime_state": runtime_state_value,
                        "source": "persisted",
                    },
                    risk_snapshot=risk_profile.to_dict(),
                )
            )
        except Exception as e:
            logger.warning("capability_persistence_failed", error=str(e))
            warnings.append(f"Capability persistence failed: {e}")

        # ── Batch audit write ──
        try:
            await self.repo.append_audit_entries(audit_entries)
        except Exception as e:
            logger.warning("audit_write_failed", error=str(e))
            warnings.append(f"Audit write failed: {e}")

        logger.info(
            "governance_stage_complete",
            user_id=user_id,
            state=state.value,
            validations=len(validations),
            rejections=sum(1 for v in validations if v.decision.value == "REJECT"),
            warnings=len(warnings),
        )

        return GovernanceResult(
            state=state,
            validations=validations,
            pause_state=pause_state,
            audit_entries=audit_entries,
            warnings=warnings,
            capabilities=capabilities,
        )
