## Why

P3-C Governance Runtime can produce governance decisions (FREEZE, REJECT, WARN) but cannot propagate them into runtime behavior. The `governance_learning_state` table has a single boolean `adaptive_enabled` — a binary switch that cannot express granular permission control. The Adaptive Runtime (`AdaptiveScoringService`, `AdaptivePolicyEngine`, `AdaptiveInterventionDial`) has no governance checkpoints — it reads preference signals and modifies weights without consulting the governance layer. This creates a structural gap: governance produces semantics, but the runtime does not enforce them.

The fix is not "wire FREEZE to pause gate" — it is introducing a **Capability Permission Layer** between governance decisions and runtime enforcement. This separates what the system *wants* to do (proposed) from what it is *allowed* to do (active), and makes governance an authoritative runtime layer rather than a diagnostic dashboard.

## What Changes

- **New: Capability Permission Model** — Replace single `adaptive_enabled` boolean with a typed `CapabilityPermissions` structure: `LEARN`, `WRITE_POLICY`, `PERSONALIZE`, `EXPERIMENT`, `MEMORY_MUTATION`. Each capability has a dependency graph and propagation semantics.
- **New: Governance → Capability Resolver** — A new module that translates `RiskProfile + GovernanceAction` into a `CapabilityDelta`. This is the missing link between governance decisions and runtime behavior.
- **New: Runtime Capability Enforcement** — `AdaptiveScoringService`, `AdaptivePolicyEngine`, and `AdaptiveInterventionDial` each gain a `capabilities` parameter. They check permissions before modifying behavior. If `WRITE_POLICY=False`, they use static/base weights.
- **New: Shadow Adaptation Model** — Separate `proposed_policy` from `active_policy`. When capabilities permit, proposed becomes active. When blocked, proposed is logged but not applied. This enables warm-start recovery and audit of "what the system would have learned."
- **New: Runtime State Semantics** — Redefine FREEZE/DEGRADED/SHADOW/RECOVERING with concrete runtime behaviors: what each state means for learning, policy mutation, personalization, and experimentation.
- **Modified: GovernancePipeline** — Output changes from `ValidationDecision` to `CapabilityPermissions`. The pipeline now resolves capabilities instead of just accepting/rejecting rewards.
- **Modified: governance_learning_state** — Extended with capability-specific fields (or replaced with a dedicated `runtime_capabilities` table).
- **Modified: pipeline_adapter.py** — Scoring service creation reads `CapabilityPermissions` instead of a boolean flag.

## Capabilities

### New Capabilities

- `governance-capability-model`: Typed capability definitions (LEARN, WRITE_POLICY, PERSONALIZE, EXPERIMENT, MEMORY_MUTATION), dependency graph, propagation semantics, veto hierarchy.
- `governance-capability-resolver`: Translates RiskProfile + GovernanceAction → CapabilityDelta. Rule-based mapping with configurable thresholds.
- `runtime-capability-enforcement`: Enforcement points in AdaptiveScoringService, AdaptivePolicyEngine, AdaptiveInterventionDial. Each reads capabilities before mutation.
- `shadow-adaptation`: proposed_policy vs active_policy separation, shadow_policy_log for blocked adaptations, warm-start recovery semantics.
- `runtime-state-semantics`: Concrete behavioral definitions for FREEZE/DEGRADED/SHADOW/RECOVERING/REVALIDATING states.

### Modified Capabilities

- `governance-pre-reward-validation`: ValidationDecision now resolves to CapabilityPermissions instead of ACCEPT/REJECT/IGNORE/FREEZE.
- `governance-adaptive-pause`: Replaced by capability-based enforcement. Single boolean replaced by typed permissions.
- `governance-audit-ledger`: Extended with capability change events (capability_granted, capability_revoked, shadow_proposed, shadow_blocked).

## Impact

- **New modules**: `services/governance/capability_resolver.py`, `services/governance/shadow_adaptation.py`
- **New model**: `models/runtime/active_policy.py` (or extended `runtime_capabilities` table)
- **Modified**: `AdaptiveScoringService`, `AdaptivePolicyEngine`, `AdaptiveInterventionDial` — each gains capability enforcement
- **Modified**: `governance_pipeline.py` — output changes to capability delta
- **Modified**: `pipeline_adapter.py` — reads capability permissions
- **Alembic migration**: 019_runtime_capability_model.py
- **Testing**: Replaces current pause gate tests with capability enforcement tests
