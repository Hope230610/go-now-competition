## Context

The Go Now backend has a complete P3-C Governance Runtime (RiskScorer, PreRewardValidator, AdaptiveLearningPauseGate, GovernancePipeline, GovernanceAuditLogger). However, verification revealed a structural gap: governance decisions cannot propagate into runtime behavior. The `governance_learning_state` table uses a single `adaptive_enabled` boolean. The Adaptive Runtime (`AdaptiveScoringService`, `AdaptivePolicyEngine`, `AdaptiveInterventionDial`) has no governance checkpoints.

The user's exploration session identified the core insight: governance should not control user behavior directly — it should control **what the system is allowed to evolve**. This requires a Capability Permission Layer between governance decisions and runtime enforcement, plus a Shadow Adaptation model that separates proposed from active policy.

## Goals / Non-Goals

**Goals:**
- Define a typed Capability Permission Model (LEARN, WRITE_POLICY, PERSONALIZE, EXPERIMENT, MEMORY_MUTATION) with dependency graph
- Design a Governance → Capability Resolver that translates RiskProfile into CapabilityDelta
- Enforce capabilities at each Adaptive Runtime entry point
- Introduce proposed vs active policy separation (Shadow Adaptation)
- Redefine FREEZE/DEGRADED/SHADOW/RECOVERING with concrete runtime semantics
- Design migration path from current boolean to capability model

**Non-Goals:**
- Modifying the RiskScorer algorithm
- Changing the existing CirculationStage pipeline structure
- Implementing P3-D reward-driven weight persistence
- Adding new risk dimensions
- Modifying the API surface

## Decisions

### Decision 1: Capability Model — 5 capabilities with dependency graph

```
Capability Graph:

  LEARN ◄─────────────── all others depend on LEARN
    │
    ├── WRITE_POLICY ◄─── EXPERIMENT depends on WRITE_POLICY
    │     │
    │     └── EXPERIMENT
    │
    ├── PERSONALIZE
    │
    └── MEMORY_MUTATION
```

**Capabilities:**

| Capability | Domain | Meaning | Default |
|-----------|--------|---------|---------|
| LEARN | Adaptive | Can the system update preference signals from outcomes? | True |
| WRITE_POLICY | Adaptive | Can the system persist new scoring weights? | True |
| PERSONALIZE | Adaptive | Can the system use preference profile in scoring? | True |
| EXPERIMENT | Adaptive | Can the system explore new intervention policies? | True |
| MEMORY_MUTATION | Adaptive | Can the system write to longitudinal preference state? | True |

**Not a Capability: INTERVENE_HIGH_PRESSURE.** This is controlled by Behavioral Runtime's existing `STATE_PRESSURE_CEILING` mechanism. Governance influences it indirectly through LEARN (if learning is frozen, pressure strategies don't evolve), not directly.

**Propagation rule:** When LEARN=False, all dependent capabilities auto-revoke. WRITE_POLICY, PERSONALIZE, EXPERIMENT, MEMORY_MUTATION all become False. This is a one-way cascade — revoking LEARN is the "nuclear option."

**Independence:** PERSONALIZE and MEMORY_MUTATION are independent of each other. You can freeze learning but still use existing preferences (PERSONALIZE=True, LEARN=False). You can stop new learning but still apply existing memory (MEMORY_MUTATION=False, but existing memory remains active).

### Decision 2: Runtime Authority Model — Three-layer power structure

```
┌─────────────────────────────────────────────────────────┐
│                GOVERNANCE RUNTIME                        │
│  Authority: Decides what the system is allowed to evolve │
│  Cannot: Directly操纵用户交互 or 选择推荐内容              │
│  Output: CapabilityPermissions                           │
├─────────────────────────────────────────────────────────┤
│                ADAPTIVE RUNTIME                          │
│  Authority: Adjusts scoring weights, policy, strength    │
│  Cannot: Bypass capability checks                        │
│  Reads: CapabilityPermissions                            │
│  Writes: active_policy (when permitted)                  │
├─────────────────────────────────────────────────────────┤
│                BEHAVIORAL RUNTIME                        │
│  Authority: Decides how to interact with user            │
│  Cannot: Modify自身策略 (read-only for adaptation)       │
│  Reads: active_policy                                    │
│  Writes: recommendation results, intervention params     │
└─────────────────────────────────────────────────────────┘
```

**Key invariant:** Governance never touches the Behavioral Runtime directly. It controls adaptation permissions. The Behavioral Runtime reads the current active policy and applies it. If capabilities are revoked, the Behavioral Runtime continues operating with the last-known-good active policy. The user experience degrades gracefully — the system becomes more conservative, not broken.

**Governance → Behavioral indirect path:**
```
Governance revokes WRITE_POLICY
    → Adaptive Runtime cannot update weights
    → Active policy remains at last-known-good values
    → Behavioral Runtime reads stale-but-valid active policy
    → User sees consistent, conservative recommendations
```

### Decision 3: Capability Propagation Layer

```
RiskProfile
    │
    ▼
GovernanceAction (ALLOW | WARN | REJECT | FREEZE)
    │
    ▼
CapabilityResolver.resolve(risk_profile, behavior_state, policy_history)
    │
    ▼
CapabilityPermissions {
    LEARN: bool,
    WRITE_POLICY: bool,
    PERSONALIZE: bool,
    EXPERIMENT: bool,
    MEMORY_MUTATION: bool,
    reason: str,
    risk_snapshot: RiskProfile,
    resolved_at: datetime
}
    │
    ├──▶ AdaptiveScoringService (reads LEARN, PERSONALIZE)
    ├──▶ AdaptivePolicyEngine (reads WRITE_POLICY, EXPERIMENT)
    ├──▶ AdaptiveInterventionDial (reads WRITE_POLICY)
    └──▶ LongitudinalPreferenceState (reads MEMORY_MUTATION)
```

**Resolution is rule-based, not ML.** The CapabilityResolver is a pure function: `RiskProfile + GovernanceAction → CapabilityPermissions`. This is intentional — the resolver must be auditable and deterministic. ML-based resolution would create a circular dependency (governance evaluating its own outputs).

**Resolution happens once per governance stage**, not per-request. The resolved capabilities are passed through the pipeline context. This avoids repeated computation and ensures consistency within a session.

### Decision 4: Shadow Adaptation — proposed vs active policy

```
Current:
  preference_profile ──▶ AdaptiveScoringService ──▶ scoring weights
                         (immediate, no separation)

Shadow model:
  preference_profile ──▶ proposed_weights ──┐
                                           ├──▶ active_weights ──▶ scoring
  active_policy_state ──────────────────────┘
                                           │
                                      capability.WRITE_POLICY?
                                      ├── True:  proposed → active
                                      └── False: active unchanged,
                                                  proposed → shadow_log
```

**Storage:** The `LongitudinalPreferenceState` table already stores per-user per-signal values across 4 timescales. Shadow adaptation adds:
- `proposed_value` (JSONB, nullable) — what the system would set if permitted
- `proposed_at` (datetime, nullable) — when the proposal was computed

When `WRITE_POLICY=True`, `proposed_value` is promoted to `value`. When `WRITE_POLICY=False`, `proposed_value` is logged but `value` is unchanged.

**FREEZE shadow behavior:** When all capabilities are revoked (FREEZE state), proposed computation stops entirely. The system enters pure observation mode — it collects signals but does not compute proposed weights. This is for safety: a frozen system should not be generating "what it would have done" when the freeze reason might be manipulation risk.

**DEGRADED shadow behavior:** When capabilities are partially reduced (e.g., EXPERIMENT=False but WRITE_POLICY=True), proposed computation continues at reduced capacity. The shadow log captures what was blocked and why.

**Warm-start recovery:** When capabilities are restored, the system reads the most recent `proposed_value` and promotes it to `value`. This avoids cold-start after recovery — the system picks up where the shadow left off.

### Decision 5: Runtime State Semantics

| State | Learning | Policy Write | Personalize | Experiment | Shadow | Recovery |
|-------|----------|-------------|-------------|------------|--------|----------|
| ACTIVE | ✓ | ✓ | ✓ | ✓ | N/A | — |
| DEGRADED | ✓ (reduced conf) | ✓ | ✓ | ✗ | ✓ (reduced) | auto |
| SHADOW | ✓ | ✗ | ✓ | ✗ | ✓ (full, blocked) | capability restore |
| FREEZE | ✗ | ✗ | ✓ (read-only) | ✗ | ✗ (computation stops) | 24h + manual |
| RECOVERING | ✓ (gradual) | ✓ (gradual) | ✓ | ✗ | ✓ | capability ramp-up |
| REVALIDATING | ✗ | ✗ | ✓ (read-only) | ✗ | ✗ | risk re-assessment |

**FREEZE vs SHADOW:**
- FREEZE = "system is potentially harmful, stop all adaptation"
- SHADOW = "system is safe but not trusted enough to write, observe and log"
- FREEZE is entered when composite_risk >= 0.8 or 5 consecutive negative rewards
- SHADOW is entered when composite_risk 0.6-0.8 or WARN state with high risk dimensions

**DEGRADED vs RECOVERING:**
- DEGRADED = "some component failed, continue with reduced capacity"
- RECOVERING = "was frozen, gradually restoring capabilities"
- DEGRADED is automatic (RiskScorer failure → default profile)
- RECOVERING requires manual governance clear + cooldown

### Decision 6: CapabilityResolver — rule-based mapping

```python
def resolve(risk: RiskProfile, behavior_state: str, policy_history: list[str]) -> CapabilityPermissions:
    # Base: all capabilities enabled
    caps = CapabilityPermissions.all_enabled()

    # FREEZE: revoke all
    if risk.governance_action == FREEZE:
        return caps.revoke_all(reason="composite_risk >= 0.8")

    # REJECT: revoke LEARN (cascades to all)
    if risk.governance_action == REJECT:
        return caps.revoke_LEARN(reason="reward rejected by governance")

    # WARN: conditional revocation
    if risk.governance_action == WARN:
        if risk.dependency_risk >= 0.6:
            caps.WRITE_POLICY = False  # stop evolving strategies
            caps.EXPERIMENT = False    # stop exploring
        if risk.manipulation_risk >= 0.6:
            caps.EXPERIMENT = False    # stop high-stimulus policies
        if risk.emotional_volatility >= 0.7:
            caps.LEARN = False         # noise too high, stop learning
            caps.MEMORY_MUTATION = False

    # ALLOW: all capabilities enabled
    return caps
```

**This is intentionally simple.** The resolver is a decision tree, not a model. It must be auditable: given the same RiskProfile, it always produces the same CapabilityPermissions. This is the governance equivalent of "explainable AI" — every permission decision can be traced to a specific risk threshold.

### Decision 7: Enforcement Points in Adaptive Runtime

```
AdaptiveScoringService.score_candidates():
    if not capabilities.LEARN or not capabilities.PERSONALIZE:
        → fall back to base ScoringService weights
    else:
        → compute adaptive weights as before

AdaptivePolicyEngine.select_policy():
    if not capabilities.WRITE_POLICY:
        → return base policy decision (no preference overrides)
    if not capabilities.EXPERIMENT:
        → exclude exploration policies from candidate set
    else:
        → select policy as before

AdaptiveInterventionDial.calibrate():
    if not capabilities.WRITE_POLICY:
        → return base calibrate() result (no preference adjustments)
    else:
        → apply preference-driven adjustments as before

LongitudinalPreferenceState.update():
    if not capabilities.MEMORY_MUTATION:
        → skip write, return existing state
    else:
        → update as before
```

**Enforcement is "check at entry, not check throughout."** Each adaptive service checks capabilities once at the start of its main method. If capabilities are revoked, it falls back immediately. This is simpler and more auditable than checking at every internal decision point.

### Decision 8: Migration — boolean to capability model

**Phase 1 (this change):** Extend `governance_learning_state` with capability columns. Add `CapabilityResolver`. Add enforcement points in adaptive services. Feature-flag the new path.

**Phase 2 (next change):** Wire `CapabilityResolver` into `GovernancePipeline`. Replace boolean check in `pipeline_adapter.py` with capability check. Remove feature flag.

**Phase 3 (P3-D prerequisite):** Introduce `proposed_value` on `LongitudinalPreferenceState`. Implement shadow adaptation logging. Add warm-start recovery.

**Backward compatibility:** During Phase 1, both paths coexist. The old boolean path is the default. The new capability path is opt-in via feature flag. This allows incremental testing without breaking existing behavior.

### Decision 9: Audit Model — capability change events

New event types for the audit log:
- `capability_resolved` — CapabilityResolver produced a CapabilityPermissions
- `capability_enforced` — An adaptive service checked and applied permissions
- `capability_revoked` — A capability was revoked (with reason)
- `capability_restored` — A capability was restored (with recovery path)
- `shadow_proposed` — Proposed weights computed but not applied
- `shadow_blocked` — Proposed weights rejected by capability check

These events form the "Runtime Truth Layer" — a complete, replayable record of every permission decision and its enforcement.

## Risks / Trade-offs

**[Risk] Capability model adds complexity to already-complex system**
→ Mitigation: The resolver is a simple decision tree. Enforcement is "check once at entry." The dependency graph is a compile-time constant, not runtime logic. Complexity is bounded.

**[Risk] Shadow adaptation may confuse future debugging**
→ Mitigation: Shadow events are append-only in the audit log. Every proposed weight is tagged with the capability that blocked it. Forensic replay can reconstruct "what the system wanted to do vs what it did."

**[Risk] Migration may introduce regression**
→ Mitigation: Phase 1 uses feature flags. Both boolean and capability paths coexist. The old path remains default until the new path is validated.

**[Trade-off] FREEZE stops shadow computation**
→ Accepted: A frozen system should not be "imagining" what it would do. This wastes resources and could generate misleading audit entries. Pure observation mode is safer.

**[Trade-off] 5 capabilities vs 3**
→ Accepted: 5 capabilities provide the granularity needed for Phase B (Reality Validation). For example, we need to test "what happens if we freeze EXPERIMENT but keep LEARN?" — this requires independent control.
