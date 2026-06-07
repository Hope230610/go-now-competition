## Context

The Go Now backend has a complete reward pipeline: `OutcomeEvaluator` produces delayed evaluations (24h/7d), `EmotionOutcomeScorer` computes outcome scores, and `OutcomePreferenceBridge` feeds evidence into longitudinal preferences. The `AdaptiveScoringService` modulates scoring weights based on `PreferenceProfile`. However, there is no governance checkpoint between reward computation and adaptive learning. The existing `GovernanceV2Enforcer` validates signal dimensions (what signals are allowed) but does not validate reward health (whether a reward should influence learning).

The `RewardSignal` model exists in the database but has no computation service. The adaptive layer (`AdaptiveScoringService`, `AdaptivePolicyEngine`, `AdaptiveInterventionDial`) exists as code but is not wired into the pipeline — it operates in memory with no persistence.

P3-C inserts a governance runtime between outcome evaluation and any future adaptive learning.

## Goals / Non-Goals

**Goals:**
- Establish a 5-dimension risk scoring system that evaluates session health independently of reward outcomes
- Gate reward signals before they can reach the adaptive layer
- Detect and pause adaptive learning when consecutive dangerous patterns emerge
- Create an append-only audit trail for all governance decisions
- Ensure the system can always fall back to static scoring

**Non-Goals:**
- Modifying `AdaptiveScoringService` weights or behavior
- Wiring adaptive variants into the pipeline
- Implementing reward-driven weight persistence
- Building a learning feedback loop (P3-D scope)
- Changing existing pipeline execution flow (additive only)

## Decisions

### Decision 1: RiskScorer as pure computation module

**Choice:** RiskScorer is a stateless pure function module, following the existing pattern of `OutcomeEvaluator`, `EmotionOutcomeScorer`, and `BehaviorProbabilityEstimator`.

**Rationale:** All existing computation services in the codebase are pure functions or stateless classes. RiskScorer fits this pattern — it receives context, returns a result, has no DB access. This makes it testable in isolation and composable in the governance pipeline.

**Alternatives considered:**
- DB-aware service with caching: adds complexity, no current need for stateful risk tracking
- Async job: risk scoring must complete before reward validation, synchronous is correct

### Decision 2: Governance stage placement — async post-session

**Choice:** The governance stage runs as an async post-session stage within the behavior orchestration, after delayed outcome evaluation completes.

```
DelayedOutcomeEvaluation
    ↓
GovernanceAuditLogger (log stage entry)
    ↓
RiskScorer (compute RiskProfile from session context)
    ↓
RewardSignalComputer (compute RewardSignal from evaluation)
    ↓
PreRewardValidator (gate: RiskProfile + RewardSignal → Decision)
    ↓
AdaptiveLearningPauseGate (check consecutive patterns)
    ↓
Future Adaptive Layer (P3-D)
```

**Rationale:** Governance must evaluate after outcome data is available but before any adaptive action. Async placement avoids blocking the recommendation pipeline. The pipeline continues to use the last-computed `PreferenceProfile` without interruption.

**Alternatives considered:**
- Inline in pipeline: would slow recommendation responses, wrong separation of concerns
- Pre-pipeline check: outcome data not yet available at that point

### Decision 3: Extend existing governance_audit_log table

**Choice:** Add `event_type`, `event_payload`, `risk_snapshot`, `decision_trace` columns to the existing `governance_audit_log` table. Keep existing columns for backward compatibility.

**Rationale:** The existing table already serves governance audit purposes. Adding reward-level events to the same table gives auditors a single, unified view of all governance decisions — both dimension-level and reward-level. Splitting into two tables would fragment the audit trail.

**Alternatives considered:**
- New `learning_audit_log` table: cleaner separation but fragments audit trail, harder to query holistically
- New `event_type` enum column: PostgreSQL check constraint on string is sufficient for the 8 event types

### Decision 4: PauseGate state in dedicated DB table

**Choice:** Create a `governance_learning_state` table to persist adaptive pause state per user per intervention family.

**Rationale:** Pause state must survive across sessions. A user who triggers a pause in session N must remain paused in session N+1. The existing `UserBehaviorState` table is already large and serves a different purpose (behavior classification). A dedicated table keeps governance state isolated and queryable.

**Schema:**
```
governance_learning_state:
  user_id (PK part 1)
  intervention_family (PK part 2)
  adaptive_enabled (bool, default true)
  pause_reason (text, nullable)
  paused_at (datetime, nullable)
  consecutive_negative_count (int, default 0)
  last_reward_score (float, nullable)
  last_evaluated_at (datetime, nullable)
```

**Alternatives considered:**
- Add fields to `UserBehaviorState`: mixes governance state with behavior classification, violates single-responsibility
- In-memory only: lost on restart, dangerous for a safety mechanism

### Decision 5: Composite risk thresholds map to governance actions

**Choice:** RiskProfile composite score determines governance action via fixed thresholds.

| composite_risk | action | meaning |
|---|---|---|
| < 0.3 | ALLOW | Normal flow, reward proceeds |
| 0.3 – 0.6 | WARN | Reward proceeds, audit logged, monitoring alert |
| 0.6 – 0.8 | REJECT | Reward blocked from adaptive layer |
| >= 0.8 | FREEZE | Adaptive layer bypassed entirely |

**Rationale:** Fixed thresholds are auditable, predictable, and prevent the governance system from being influenced by the learning it gates. Dynamic thresholds would create a circular dependency.

**Alternatives considered:**
- Per-user adaptive thresholds: would require the governance system to learn, contradicting governance independence
- Simple binary (allow/reject): loses nuance of WARN and FREEZE states

### Decision 6: PauseGate trigger — 5 consecutive negative rewards

**Choice:** Pause triggers when 5 consecutive rewards for the same `(user_id, intervention_family)` have `reward_score <= -0.4`. Recovery requires 24h cooldown + manual governance clear.

**Rationale:** The threshold of -0.4 (not 0.0) filters out mildly negative rewards that are normal noise. The count of 5 provides statistical significance. Grouping by `intervention_family` (not just user) ensures that a user getting bad咖啡 recommendations doesn't pause outdoor recommendations.

**Intervention family mapping:**
- `empathy_only` → "empathy"
- `gentle_push`, `neutral_suggestion`, `direct_suggestion` → "activation"
- `adventure_prompt` → "exploration"
- `memory_reinforce`, `milestone_acknowledge` → "reinforcement"
- `reduce_density` → "density"

**Alternatives considered:**
- Simple count without family grouping: too coarse, one bad policy pauses all learning
- Time-windowed (5 in 7 days): adds complexity, consecutive is simpler and sufficient for MVP

## Risks / Trade-offs

**[Risk] Governance adds latency to post-session processing**
→ Mitigation: Governance runs async, does not block the recommendation pipeline. Users never wait for governance decisions. Latency budget is generous (post-session, not real-time).

**[Risk] Fixed thresholds may be too aggressive or too lenient**
→ Mitigation: Thresholds are constants in code, easy to tune. WARN state provides early signal before REJECT/FREEZE. Audit trail captures all decisions for post-hoc analysis.

**[Risk] PauseGate recovery requires manual intervention**
→ Mitigation: By design. Automated recovery from dangerous patterns would reintroduce the risk P3-C is built to prevent. Manual clear is a feature, not a bug.

**[Risk] RiskScorer dimensions may not capture all failure modes**
→ Mitigation: 5 dimensions cover the primary failure modes identified in AI Companion products. GovernanceAuditLogger captures all decisions for later analysis. New dimensions can be added without changing the framework.

**[Trade-off] Governance is conservative — some valid rewards will be rejected**
→ Accepted: False positives (rejecting healthy rewards) are safer than false negatives (allowing harmful rewards). The system errs on the side of caution. WARN state providesgraduation before full REJECT.
