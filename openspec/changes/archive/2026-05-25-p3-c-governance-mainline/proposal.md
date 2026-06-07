## Why

The system can already compute outcome evaluations and longitudinal preference signals, but there is no governance layer between reward computation and adaptive learning. Without this boundary, harmful learning patterns — emotional pressure reinforcement, dependency optimization, manipulative intervention escalation, and noise-driven weight drift — will propagate unchecked into the adaptive layer when P3-D is enabled. P3-C establishes the governance runtime that makes safe learning possible.

## What Changes

- **New: GovernanceAuditLogger** — Extends the existing `governance_audit_log` table with event-level taxonomy (`risk_scored`, `reward_computed`, `reward_accepted`, `reward_rejected`, `adaptive_learning_paused`, `adaptive_learning_resumed`, `adaptive_layer_bypassed`) and append-only enforcement. No UPDATE/DELETE permitted.
- **New: RiskScorer** — Computes a 5-dimension `RiskProfile` (emotional_pressure, dependency_risk, manipulation_risk, intervention_escalation, emotional_volatility) from session context, behavior state, intervention snapshot, and policy log. Explicitly independent of RewardSignal to prevent result contamination.
- **New: RewardSignalComputer** — Passive reward computation from PendingEvaluation and SessionTrace. Produces `RewardSignal` records with `reward_score` in [-1.0, +1.0]. Current phase: compute only, never flows to weight modification.
- **New: PreRewardValidator** — Gates reward signals before they reach the adaptive layer using RiskProfile + GovernancePolicy. Decisions: ACCEPT, REJECT, IGNORE, FREEZE. This is the core boundary enforcement point.
- **New: AdaptiveLearningPauseGate** — Detects consecutive dangerous reward patterns (5 consecutive rewards with score <= -0.4 per user+intervention_family) and bypasses the adaptive layer, falling back to static scoring. Recovery requires 24h cooldown + manual governance clear.
- **Modified: behavioral-governance spec** — Adds reward-level governance requirements (reward validation, adaptive layer bypass, governance replayability) to the existing dimension-level governance requirements.
- **Modified: behavioral-outcome-learning spec** — Outcome evaluation records now include `risk_profile_snapshot` to link evaluations with their governance context.
- **Modified: reward_signals model** — Adds `validation_status` and `governance_action` fields to persist governance decisions alongside reward computation.

## Capabilities

### New Capabilities

- `governance-risk-scoring`: 5-dimension risk assessment of sessions/interventions before reward computation. Covers emotional pressure, dependency risk, manipulation risk, intervention escalation, and emotional volatility detection.
- `governance-reward-computation`: Passive reward signal computation from behavioral outcomes. Compute-only in current phase — no adaptive learning integration.
- `governance-pre-reward-validation`: Decision layer that accepts, rejects, ignores, or freezes reward signals based on risk profile and governance policy. Core boundary between outcome evaluation and adaptive learning.
- `governance-adaptive-pause`: Adaptive layer bypass mechanism triggered by consecutive dangerous reward patterns. Falls back to static scoring. Recovery requires explicit governance action.
- `governance-audit-ledger`: Append-only governance event log with full taxonomy for reward lifecycle, risk scoring, validation decisions, and adaptive layer state changes.

### Modified Capabilities

- `behavioral-governance`: Adds reward-level governance requirements (pre-reward validation, adaptive bypass, governance replayability) to complement existing dimension-level governance.
- `behavioral-outcome-learning`: Outcome evaluation records now carry risk profile snapshots for governance traceability.

## Impact

- **Models**: `governance_audit_log` table gains `event_type`, `event_payload`, `risk_snapshot`, `decision_trace` columns. `reward_signals` table gains `validation_status`, `governance_action`. `outcome_evaluation_records` table gains `risk_profile_snapshot`.
- **Pipeline integration**: New governance stage inserted between delayed outcome evaluation and any future adaptive learning. Does not modify existing pipeline execution flow — additive only.
- **AdaptiveScoring**: Remains untouched. Adaptive layer is explicitly excluded from P3-C scope. Governance layer is a prerequisite, not a modification.
- **Testing**: 4 mandatory E2E test cases covering frozen+high-pressure rejection, dependency pattern pause, volatility-based ignore, and normal acceptance paths.
