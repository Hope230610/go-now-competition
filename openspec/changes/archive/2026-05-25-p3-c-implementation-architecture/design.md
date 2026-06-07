## Context

The P3-C Governance Mainline proposal defined five governance modules (RiskScorer, RewardSignalComputer, PreRewardValidator, AdaptiveLearningPauseGate, GovernanceAuditLogger) and their behavioral contracts. This design specifies how they fit into the existing Behavior OS architecture.

The existing backend follows strict patterns:
- **Pure computation first**: Business logic in stateless classes with no DB access, then async DB wrapper layer
- **No DI framework**: Services instantiated inline, `db: AsyncSession` passed to methods
- **Circulation pipeline**: 12-stage `CirculationStage` pipeline with `StagePipeline.register()`, governance gate pattern blocks `ADAPTIVE_REFRESH` on failure
- **Audit via dicts**: Audit entries are plain dicts, persisted by the caller (orchestrator), not by the enforcer
- **Pydantic for API, dataclass for internal contracts**: Two schema styles for different boundaries

## Goals / Non-Goals

**Goals:**
- Define the exact package layout and module structure for `services/governance/`
- Specify every service interface (method signatures, input/output types)
- Design the governance lifecycle state machine
- Define typed event contracts for all governance events
- Specify repository interfaces for DB persistence
- Map the complete E2E runtime sequence from trigger to completion

**Non-Goals:**
- Implementing the modules (this is architecture, not code)
- Modifying existing modules beyond integration points
- Designing the P3-D adaptive learning layer
- API endpoint design (governance is internal, not user-facing)

## Decisions

### Decision 1: Package layout — flat governance package

```
backend/app/services/governance/
├── __init__.py              # Public API re-exports
├── risk_scorer.py           # Type A: pure computation
├── reward_signal_computer.py # Type A: pure computation
├── pre_reward_validator.py  # Type A: pure computation
├── audit_logger.py          # Type B: async DB (audit log writes)
├── pause_gate.py            # Type B: async DB (learning state R/W)
└── governance_pipeline.py   # Orchestrator: chains all modules

backend/app/repositories/
└── governance_repository.py # Type B: async DB (all governance queries)

backend/app/schemas/
└── governance.py            # All governance data contracts

backend/app/models/runtime/
└── governance_learning_state.py  # New ORM model
```

**Rationale:** Follows the existing pattern where `services/` contains domain logic and `repositories/` contains DB access. The governance package is flat (not nested) because there are only 6 modules — nesting would add complexity without benefit. `governance_pipeline.py` is the orchestrator that chains the pure modules with the DB-aware modules.

**Alternatives considered:**
- Nested `services/governance/risk/`, `services/governance/reward/`: over-engineered for 6 modules
- Single `governance_service.py`: too many responsibilities in one file, violates the codebase's one-concept-per-file pattern

### Decision 2: Two-layer service architecture

```
┌─────────────────────────────────────────────┐
│            ORCHESTRATION LAYER               │
│  governance_pipeline.py                      │
│  - Chains pure modules + DB modules          │
│  - Manages lifecycle state                   │
│  - Owns audit log writes                     │
│  - Returns GovernanceResult to caller        │
├─────────────────────────────────────────────┤
│           PURE COMPUTATION LAYER             │
│  risk_scorer.py                              │
│  reward_signal_computer.py                   │
│  pre_reward_validator.py                     │
│  - No DB access                              │
│  - Stateless, deterministic                  │
│  - Testable in isolation                     │
├─────────────────────────────────────────────┤
│              DB ACCESS LAYER                 │
│  audit_logger.py                             │
│  pause_gate.py                               │
│  governance_repository.py                    │
│  - Async DB operations                       │
│  - Session passed to methods                 │
│  - Upsert patterns for state persistence     │
└─────────────────────────────────────────────┘
```

**Rationale:** The orchestration layer (`governance_pipeline.py`) is the only module that imports both pure modules and DB modules. This prevents circular dependencies and keeps the pure modules testable without DB fixtures.

**Alternatives considered:**
- Flat: all modules at same level with no orchestration layer: each module would need to know about the others, creating coupling
- Each pure module wraps itself with DB: violates the "pure computation first" pattern

### Decision 3: Governance lifecycle state machine

```
                    ┌──────────┐
                    │   IDLE   │
                    └────┬─────┘
                         │ trigger received
                         ▼
                    ┌──────────┐
            ┌──────│ SCORING  │──────┐
            │      └──────────┘      │
            │ risk computed          │ risk computation failed
            ▼                        ▼
       ┌──────────┐            ┌──────────┐
       │COMPUTING │            │ DEGRADED │
       └────┬─────┘            └────┬─────┘
            │ reward computed        │ skip reward, log warning
            ▼                        │
       ┌──────────┐                  │
       │VALIDATING│◀─────────────────┘
       └────┬─────┘
            │ decision made
            ▼
     ┌──────┴──────┐
     │             │
     ▼             ▼
┌─────────┐  ┌──────────┐
│ PAUSING │  │ COMPLETE │
└────┬────┘  └──────────┘
     │ pause check done
     ▼
┌──────────┐
│ COMPLETE │
└──────────┘

Terminal states: COMPLETE, REJECTED, FROZEN
```

**States:**
- `IDLE`: No governance in progress
- `SCORING`: RiskScorer computing RiskProfile
- `COMPUTING`: RewardSignalComputer computing RewardSignal
- `VALIDATING`: PreRewardValidator making decision
- `PAUSING`: AdaptiveLearningPauseGate checking consecutive patterns
- `COMPLETE`: Governance pipeline finished (reward accepted or ignored)
- `DEGRADED`: Risk computation failed, pipeline continues with degraded data
- `REJECTED`: Reward rejected by PreRewardValidator (terminal)
- `FROZEN`: Adaptive layer frozen by PauseGate (terminal for this session)

**Rationale:** The state machine makes the governance lifecycle explicit and debuggable. Each state transition produces an audit event. DEGRADED state allows the pipeline to continue when non-critical components fail (risk scoring) while still blocking on critical failures (validation).

**Alternatives considered:**
- No state machine, just function calls: harder to debug, no explicit error states, no audit trail for state transitions
- Complex state machine with retries: over-engineered for MVP; retries are handled at the stage pipeline level

### Decision 4: Event contracts — typed dataclasses

```python
@dataclass
class RiskProfile:
    emotional_pressure: float      # [0.0, 1.0]
    dependency_risk: float         # [0.0, 1.0]
    manipulation_risk: float       # [0.0, 1.0]
    intervention_escalation: float # [0.0, 1.0]
    emotional_volatility: float    # [0.0, 1.0]
    composite_risk: float          # [0.0, 1.0]
    governance_action: GovernanceAction  # ALLOW | WARN | REJECT | FREEZE
    reasoning: dict[str, str]      # dimension → explanation

@dataclass
class RewardSignalData:
    reward_score: float            # [-1.0, +1.0]
    component_signals: dict[str, float]  # component → normalized score
    confidence: float              # [0.0, 1.0]
    recommendation_item_id: int
    user_id: int

@dataclass
class ValidationDecision:
    decision: ValidationAction     # ACCEPT | REJECT | IGNORE | FREEZE
    reasoning: str
    risk_snapshot: RiskProfile
    reward_snapshot: RewardSignalData

@dataclass
class PauseState:
    user_id: int
    intervention_family: str
    adaptive_enabled: bool
    consecutive_negative_count: int
    pause_reason: str | None
    paused_at: datetime | None

@dataclass
class GovernanceAuditEntry:
    user_id: int
    event_type: str                # from EVENT_TYPE_TAXONOMY
    event_payload: dict
    risk_snapshot: dict | None
    decision_trace: dict | None
    timestamp: datetime

@dataclass
class GovernanceResult:
    state: GovernanceState
    validations: list[ValidationDecision]
    pause_state: PauseState | None
    audit_entries: list[GovernanceAuditEntry]
    warnings: list[str]
```

**Rationale:** Dataclasses (not Pydantic) for internal contracts, following the existing pattern in `behavior.py` (BehaviorProbability, PolicyDecision, InterventionProfile are all dataclasses). Enums for GovernanceAction, ValidationAction, GovernanceState ensure type safety.

**Alternatives considered:**
- Pydantic models: heavier than needed for internal contracts, no serialization benefit since these never cross API boundaries
- Plain dicts: loses type safety, harder to test, no IDE support

### Decision 5: Async orchestration — new circulation stage

The governance reward pipeline registers as a new stage `GOVERNANCE_REWARD` between `DELAYED_OUTCOME_EVALUATION` and `GOVERNANCE_VALIDATION` in the `CirculationStage` enum.

```python
# In orchestrator.py, stage registration:
pipeline.register(CirculationStage.GOVERNANCE_REWARD, governance_reward_stage)

# Stage function signature (matches existing pattern):
async def governance_reward_stage(
    job: CirculationJob,
    context: dict[str, Any]
) -> dict:
    """Run governance reward pipeline for this session."""
    # 1. Extract outcome_records from context["delayed_outcome_evaluation"]
    # 2. Run governance_pipeline.run_governance_stage(...)
    # 3. Store result in context["governance_reward"]
    # 4. Return {"passed": bool, "rejections": list, "pauses": list}
```

**Gate behavior:** `GOVERNANCE_REWARD` is a hard gate. If `passed=False`, `ADAPTIVE_REFRESH` is marked `SKIPPED` (same pattern as existing `GOVERNANCE_VALIDATION`).

**Rationale:** Fits the existing stage pipeline pattern exactly. The stage function is async, takes `(job, context)`, returns a dict, and the pipeline handles retry/backoff. Governance reward runs before the existing governance validation stage — reward governance is a prerequisite for dimension governance.

**Alternatives considered:**
- Modify existing `GOVERNANCE_VALIDATION` stage: would mix reward governance with dimension governance, violating separation of concerns
- Separate job: governance should run in the same circulation job as the session it governs, not as a separate async task

### Decision 6: Repository interface — single governance repository

```python
class GovernanceRepository:
    def __init__(self, db: AsyncSession): ...

    # Learning state
    async def get_learning_state(
        self, user_id: int, intervention_family: str
    ) -> GovernanceLearningState | None: ...

    async def upsert_learning_state(
        self, state: GovernanceLearningState
    ) -> GovernanceLearningState: ...

    async def get_all_learning_states(
        self, user_id: int
    ) -> list[GovernanceLearningState]: ...

    async def reset_learning_state(
        self, user_id: int, intervention_family: str
    ) -> None: ...

    # Audit log (append-only)
    async def append_audit_entry(
        self, entry: GovernanceAuditEntry
    ) -> None: ...

    async def query_audit_entries(
        self,
        user_id: int,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        event_type: str | None = None,
    ) -> list[GovernanceAuditLogEntry]: ...
```

**Rationale:** Single repository for all governance DB access, following the existing pattern (one repository per domain entity). The repository is the only module that imports SQLAlchemy models — `audit_logger.py` and `pause_gate.py` call the repository, they don't touch the ORM directly.

**Alternatives considered:**
- Separate repositories for audit log and learning state: two repositories for one domain is over-splitting
- No repository, direct ORM in services: violates the existing repository pattern

### Decision 7: Audit persistence flow

```
governance_pipeline.py
    │
    ├── risk_scorer.compute() → RiskProfile
    │       │
    │       └── governance_audit_entry(
    │               event_type="risk_scored",
    │               event_payload=risk_profile.to_dict(),
    │               risk_snapshot=risk_profile.to_dict()
    │           )
    │
    ├── reward_signal_computer.compute() → RewardSignalData
    │       │
    │       └── governance_audit_entry(
    │               event_type="reward_computed",
    │               event_payload=reward.to_dict()
    │           )
    │
    ├── pre_reward_validator.validate() → ValidationDecision
    │       │
    │       └── governance_audit_entry(
    │               event_type="reward_{accepted|rejected|ignored}",
    │               event_payload=decision.to_dict(),
    │               risk_snapshot=risk_profile.to_dict(),
    │               decision_trace={"path": [...]}
    │           )
    │
    ├── pause_gate.check_and_update() → PauseState
    │       │
    │       └── governance_audit_entry(
    │               event_type="adaptive_learning_paused",
    │               event_payload=pause_state.to_dict()
    │           )
    │
    └── audit_logger.append_all(entries)  ← single DB write
            │
            └── governance_repository.append_audit_entry()
```

**Key principle:** Pure modules produce audit entries as dicts. The orchestrator collects them. A single DB write at the end persists all entries. This matches the existing pattern where `GovernanceV2Enforcer.create_audit_entry()` returns a dict and the caller persists it.

**Rationale:** Batching audit writes reduces DB round trips. The orchestrator owns persistence, not the individual modules. This keeps modules pure and testable.

**Alternatives considered:**
- Each module writes its own audit entry: adds DB dependency to pure modules, violates the architecture
- Write after each step: 4 DB round trips instead of 1, slower but more durable; acceptable trade-off for MVP

### Decision 8: E2E runtime sequence

```
POST-SESSION TRIGGER
    │
    ▼
orchestrator.dispatch_session_circulation()
    │
    ▼
CirculationJob enters queue (priority=NORMAL)
    │
    ▼
Stage: DELAYED_OUTCOME_EVALUATION
    │ OutcomeEvaluator evaluates pending records
    │ EmotionOutcomeScorer computes scores
    │ context["delayed_outcome_evaluation"] = evaluation_results
    │
    ▼
Stage: GOVERNANCE_REWARD (NEW — hard gate)
    │
    ├── Load context:
    │   outcome_records = context["delayed_outcome_evaluation"]
    │   session_context = context["interpretation"]
    │   behavior_state = context["intake"]
    │
    ├── RiskScorer.compute(RiskScoringContext(...))
    │   → RiskProfile
    │   → audit entry: risk_scored
    │
    ├── For each outcome_record:
    │   ├── RewardSignalComputer.compute(evaluation, outcome, trace)
    │   │   → RewardSignalData
    │   │   → audit entry: reward_computed
    │   │
    │   ├── PreRewardValidator.validate(reward, risk_profile)
    │   │   → ValidationDecision
    │   │   → audit entry: reward_{accepted|rejected|ignored}
    │   │
    │   └── AdaptiveLearningPauseGate.check_and_update(...)
    │       → PauseState (if triggered)
    │       → audit entry: adaptive_learning_paused
    │
    ├── audit_logger.append_all(all_audit_entries)
    │
    └── context["governance_reward"] = GovernanceResult(...)
    │
    ▼
Stage: GOVERNANCE_VALIDATION (existing)
    │ GovernanceV2Enforcer validates signal dimensions
    │ context["governance_validation"] = validation_result
    │
    ▼
Stage: ADAPTIVE_REFRESH
    │ if governance_reward.passed AND governance_validation.passed:
    │   → proceed with adaptive updates
    │ else:
    │   → SKIPPED (logged, no adaptive action)
    │
    ▼
Stage: OBSERVABILITY
    │ Log governance metrics
    │ Runtime health check
```

**Rationale:** Governance reward runs as a single stage that internally chains all 5 modules. The stage pipeline handles retry/backoff. The result is stored in context for downstream stages to read. This is the same pattern as every other stage in the pipeline.

**Alternatives considered:**
- Each governance module as its own stage: 5 stages for one logical operation, too granular for the pipeline
- Inline in DELAYED_OUTCOME_EVALUATION: mixes evaluation with governance, violates separation of concerns

## Risks / Trade-offs

**[Risk] Governance stage adds latency to post-session circulation**
→ Mitigation: Governance is async and post-session. Users never wait. The stage runs in the background via `asyncio.create_task`. Latency budget is seconds, not milliseconds.

**[Risk] Single audit write at end loses entries on mid-pipeline crash**
→ Mitigation: Acceptable for MVP. If the pipeline crashes after risk scoring but before audit write, the risk profile is recomputed on retry. The stage pipeline has retry with exponential backoff. In production, consider write-ahead logging for audit entries.

**[Risk] Flat package may need restructuring as governance grows**
→ Mitigation: 6 modules is within the comfortable range for a flat package. If P3-D adds learning governance, the package can be refactored to `services/governance/reward/` and `services/governance/learning/` without changing external interfaces.

**[Risk] Governance lifecycle state machine adds complexity to debugging**
→ Mitigation: The state machine is internal to `governance_pipeline.py`. It's not exposed to the stage pipeline. Debugging uses the audit log, not the state machine. The state machine exists for code clarity, not runtime observability.
