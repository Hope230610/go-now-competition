## ADDED Requirements

### Requirement: Governance reward stage registration
The governance reward pipeline SHALL register as a new `CirculationStage.GOVERNANCE_REWARD` in the stage pipeline, positioned between `DELAYED_OUTCOME_EVALUATION` and `GOVERNANCE_VALIDATION`. The stage SHALL be a hard gate — if it fails, `ADAPTIVE_REFRESH` SHALL be skipped.

#### Scenario: Stage registered in pipeline
- **WHEN** the orchestrator initializes the stage pipeline
- **THEN** `GOVERNANCE_REWARD` SHALL be registered between `DELAYED_OUTCOME_EVALUATION` and `GOVERNANCE_VALIDATION`

#### Scenario: Gate blocks adaptive refresh on failure
- **WHEN** `GOVERNANCE_REWARD` stage fails after retries
- **THEN** `ADAPTIVE_REFRESH` SHALL be marked SKIPPED with reason "governance_reward_failed"

### Requirement: Stage function signature
The governance reward stage function SHALL follow the existing stage pattern: `async def governance_reward_stage(job: CirculationJob, context: dict[str, Any]) -> dict`. It SHALL extract inputs from pipeline context and store results back into context under key `"governance_reward"`.

#### Scenario: Stage reads from context
- **WHEN** the governance reward stage executes
- **THEN** it SHALL read `context["delayed_outcome_evaluation"]`, `context["interpretation"]`, and `context["intake"]` for input data

#### Scenario: Stage writes to context
- **WHEN** the governance reward stage completes
- **THEN** it SHALL store `GovernanceResult` in `context["governance_reward"]`

### Requirement: Stage return contract
The governance reward stage SHALL return a dict with: `passed` (bool, True if state is COMPLETE), `rejections` (list of rejected reward IDs), `pauses` (list of triggered pause families), `warnings` (list of degradation messages). This matches the existing stage return pattern.

#### Scenario: Successful stage return
- **WHEN** all rewards are accepted and no pauses triggered
- **THEN** the return dict SHALL be `{"passed": True, "rejections": [], "pauses": [], "warnings": []}`

#### Scenario: Rejection in return
- **WHEN** PreRewardValidator rejects a reward
- **THEN** the return dict SHALL include the rejected recommendation_item_id in `rejections`

### Requirement: Context data flow
The governance stage SHALL read these context keys from prior stages:
- `context["delayed_outcome_evaluation"]` → list of evaluation records with outcomes
- `context["interpretation"]` → session context with emotion analysis
- `context["intake"]` → behavior state and trajectory summary

The stage SHALL write:
- `context["governance_reward"]` → GovernanceResult

#### Scenario: Missing context handled gracefully
- **WHEN** `context["delayed_outcome_evaluation"]` is empty or missing
- **THEN** the governance stage SHALL return `{"passed": True, "rejections": [], "pauses": [], "warnings": ["no_outcomes_to_govern"]}`

### Requirement: Stage retry configuration
The governance reward stage SHALL have retry configuration: max_retries=2, backoff_base=1.0, backoff_max=4.0. Retry SHALL apply to DB-write failures only (audit log persistence). Computation failures (RiskScorer, RewardSignalComputer) SHALL NOT trigger retries — they enter DEGRADED state instead.

#### Scenario: DB failure retried
- **WHEN** `audit_logger.append_all()` raises a DB connection error
- **THEN** the stage SHALL retry up to 2 times with exponential backoff

#### Scenario: Computation failure not retried
- **WHEN** `risk_scorer.compute()` raises a ValueError
- **THEN** the stage SHALL enter DEGRADED state without retrying
