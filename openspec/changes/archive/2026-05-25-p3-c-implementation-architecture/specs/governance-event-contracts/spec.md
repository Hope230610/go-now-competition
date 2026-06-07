## ADDED Requirements

### Requirement: RiskProfile dataclass
`RiskProfile` SHALL be a Python `@dataclass` with fields: `emotional_pressure` (float, 0.0–1.0), `dependency_risk` (float, 0.0–1.0), `manipulation_risk` (float, 0.0–1.0), `intervention_escalation` (float, 0.0–1.0), `emotional_volatility` (float, 0.0–1.0), `composite_risk` (float, 0.0–1.0), `governance_action` (GovernanceAction enum), `reasoning` (dict[str, str]). SHALL include a `to_dict()` method for audit serialization.

#### Scenario: RiskProfile serializable to dict
- **WHEN** `risk_profile.to_dict()` is called
- **THEN** it SHALL return a plain dict with all fields, including `governance_action.value` for the enum

#### Scenario: RiskProfile created from computation
- **WHEN** RiskScorer produces a result
- **THEN** it SHALL be a RiskProfile dataclass with all fields populated

### Requirement: RewardSignalData dataclass
`RewardSignalData` SHALL be a Python `@dataclass` with fields: `reward_score` (float, -1.0–+1.0), `component_signals` (dict[str, float]), `confidence` (float, 0.0–1.0), `recommendation_item_id` (int), `user_id` (int). SHALL include a `to_dict()` method for audit serialization.

#### Scenario: RewardSignalData serializable to dict
- **WHEN** `reward_signal.to_dict()` is called
- **THEN** it SHALL return a plain dict with all fields

### Requirement: ValidationDecision dataclass
`ValidationDecision` SHALL be a Python `@dataclass` with fields: `decision` (ValidationAction enum: ACCEPT | REJECT | IGNORE | FREEZE), `reasoning` (str), `risk_snapshot` (RiskProfile), `reward_snapshot` (RewardSignalData). SHALL include a `to_dict()` method for audit serialization.

#### Scenario: ValidationDecision captures full context
- **WHEN** PreRewardValidator produces a decision
- **THEN** the ValidationDecision SHALL contain the RiskProfile that drove the decision and the RewardSignalData that was evaluated

### Requirement: PauseState dataclass
`PauseState` SHALL be a Python `@dataclass` with fields: `user_id` (int), `intervention_family` (str), `adaptive_enabled` (bool), `consecutive_negative_count` (int), `pause_reason` (str | None), `paused_at` (datetime | None). SHALL include a `to_dict()` method for audit serialization.

#### Scenario: PauseState represents current pause status
- **WHEN** AdaptiveLearningPauseGate checks and updates state
- **THEN** it SHALL return a PauseState with the current state after the update

### Requirement: GovernanceAuditEntry dataclass
`GovernanceAuditEntry` SHALL be a Python `@dataclass` with fields: `user_id` (int), `event_type` (str, from EVENT_TYPE_TAXONOMY), `event_payload` (dict), `risk_snapshot` (dict | None), `decision_trace` (dict | None), `timestamp` (datetime). The EVENT_TYPE_TAXONOMY SHALL be a module-level frozenset: `{"risk_scored", "reward_computed", "reward_accepted", "reward_rejected", "reward_ignored", "adaptive_learning_paused", "adaptive_learning_resumed", "adaptive_layer_bypassed", "governance_degraded"}`.

#### Scenario: Event type validated against taxonomy
- **WHEN** a GovernanceAuditEntry is created with event_type "reward_accepted"
- **THEN** it SHALL be accepted (in taxonomy)

#### Scenario: Unknown event type rejected
- **WHEN** a GovernanceAuditEntry is created with event_type "weight_adjusted"
- **THEN** a ValueError SHALL be raised (not in taxonomy for P3-C)

### Requirement: GovernanceResult dataclass
`GovernanceResult` SHALL be a Python `@dataclass` with fields: `state` (GovernanceState enum), `validations` (list[ValidationDecision]), `pause_state` (PauseState | None), `audit_entries` (list[GovernanceAuditEntry]), `warnings` (list[str]). This is the return type of `governance_pipeline.run_governance_stage()`.

#### Scenario: GovernanceResult returned to orchestrator
- **WHEN** the governance pipeline completes
- **THEN** it SHALL return a GovernanceResult with the final state, all validation decisions, any pause state, all audit entries, and any warnings

### Requirement: Enum definitions
The following enums SHALL be defined in `backend/app/schemas/governance.py`:
- `GovernanceAction(StrEnum)`: ALLOW, WARN, REJECT, FREEZE
- `ValidationAction(StrEnum)`: ACCEPT, REJECT, IGNORE, FREEZE
- `GovernanceState(StrEnum)`: IDLE, SCORING, COMPUTING, VALIDATING, PAUSING, COMPLETE, DEGRADED, REJECTED, FROZEN

#### Scenario: Enums used in dataclass fields
- **WHEN** RiskProfile.governance_action is set
- **THEN** it SHALL be a GovernanceAction enum value

#### Scenario: Enums serializable
- **WHEN** `GovernanceAction.ALLOW.value` is accessed
- **THEN** it SHALL return the string "ALLOW"
