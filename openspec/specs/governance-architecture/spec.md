## ADDED Requirements

### Requirement: Governance package structure
The governance runtime SHALL live in `backend/app/services/governance/` as a flat package containing exactly 6 modules: `risk_scorer.py` (pure computation), `reward_signal_computer.py` (pure computation), `pre_reward_validator.py` (pure computation), `audit_logger.py` (async DB), `pause_gate.py` (async DB), `governance_pipeline.py` (orchestrator). Each module SHALL follow the existing service archetypes: Type A (pure, stateless, no DB) for computation modules, Type B (async, DB-session-injected) for persistence modules.

#### Scenario: Package contains exactly 6 modules
- **WHEN** the governance package is imported
- **THEN** it SHALL expose exactly 6 public modules via `__init__.py` re-exports

#### Scenario: Pure modules have no DB dependency
- **WHEN** `risk_scorer.py`, `reward_signal_computer.py`, or `pre_reward_validator.py` is imported
- **THEN** they SHALL NOT import from `sqlalchemy`, `app.repositories`, or any DB-accessing module

### Requirement: Governance repository separation
All governance DB access SHALL go through `backend/app/repositories/governance_repository.py`. The `audit_logger.py` and `pause_gate.py` modules SHALL NOT import SQLAlchemy models directly — they SHALL call repository methods. This maintains the existing pattern where repositories are the sole DB access layer.

#### Scenario: Audit logger delegates to repository
- **WHEN** `audit_logger.append_all()` is called
- **THEN** it SHALL call `governance_repository.append_audit_entry()` for each entry, not write to the ORM directly

#### Scenario: Pause gate delegates to repository
- **WHEN** `pause_gate.check_and_update()` reads or writes learning state
- **THEN** it SHALL call `governance_repository.get_learning_state()` and `governance_repository.upsert_learning_state()`

### Requirement: Schema location
All governance data contracts (RiskProfile, ValidationDecision, PauseState, GovernanceAuditEntry, GovernanceResult, event enums) SHALL be defined in `backend/app/schemas/governance.py`. Internal contracts SHALL use Python `@dataclass` (not Pydantic), following the existing pattern in `behavior.py`.

#### Scenario: Internal contracts are dataclasses
- **WHEN** RiskProfile, ValidationDecision, PauseState, GovernanceAuditEntry, GovernanceResult are defined
- **THEN** they SHALL be `@dataclass` classes, not Pydantic `BaseModel`

#### Scenario: Enums for governance actions
- **WHEN** GovernanceAction, ValidationAction, GovernanceState are defined
- **THEN** they SHALL be Python `enum.Enum` (or `StrEnum`) subclasses

### Requirement: Model location
The `GovernanceLearningState` SQLAlchemy model SHALL be defined in `backend/app/models/runtime/governance_learning_state.py` and exported from `backend/app/models/runtime/__init__.py`. It SHALL follow the existing runtime model pattern: standalone class inheriting from `Base`, no `IDMixin`, composite primary key.

#### Scenario: Model follows runtime pattern
- **WHEN** `GovernanceLearningState` is defined
- **THEN** it SHALL inherit from `Base` (not `IDMixin`), use composite PK on `(user_id, intervention_family)`, and include table comment
