## ADDED Requirements

### Requirement: GovernanceRepository class
`GovernanceRepository` SHALL be defined in `backend/app/repositories/governance_repository.py`. Constructor SHALL accept `db: AsyncSession` and store it as `self.db`. All methods SHALL be async. The repository SHALL be the sole DB access layer for governance state and audit log.

#### Scenario: Repository instantiated with session
- **WHEN** `GovernanceRepository(db)` is called
- **THEN** it SHALL store the session and be ready for async operations

### Requirement: Learning state CRUD
The repository SHALL provide: `get_learning_state(user_id, intervention_family) -> GovernanceLearningState | None`, `upsert_learning_state(state) -> GovernanceLearningState`, `get_all_learning_states(user_id) -> list[GovernanceLearningState]`, `reset_learning_state(user_id, intervention_family) -> None`.

#### Scenario: Get existing learning state
- **WHEN** `get_learning_state(1, "empathy")` is called and a row exists
- **THEN** it SHALL return the GovernanceLearningState model instance

#### Scenario: Get non-existent learning state
- **WHEN** `get_learning_state(999, "empathy")` is called and no row exists
- **THEN** it SHALL return None

#### Scenario: Upsert creates new state
- **WHEN** `upsert_learning_state(state)` is called with a new (user_id, intervention_family)
- **THEN** a new row SHALL be inserted

#### Scenario: Upsert updates existing state
- **WHEN** `upsert_learning_state(state)` is called with an existing (user_id, intervention_family)
- **THEN** the existing row SHALL be updated with new values

#### Scenario: Reset clears learning state
- **WHEN** `reset_learning_state(1, "empathy")` is called
- **THEN** the row SHALL be deleted or reset to defaults (adaptive_enabled=True, consecutive_negative_count=0)

### Requirement: Audit log append-only writes
The repository SHALL provide: `append_audit_entry(entry: GovernanceAuditEntry) -> None`. This method SHALL insert a new row into `governance_audit_log`. It SHALL NOT update or delete existing rows. The method SHALL call `await self.db.flush()` after insert.

#### Scenario: Audit entry appended
- **WHEN** `append_audit_entry(entry)` is called
- **THEN** a new row SHALL be inserted into `governance_audit_log` with all fields from the GovernanceAuditEntry

#### Scenario: No UPDATE or DELETE
- **WHEN** any method on GovernanceRepository is called
- **THEN** it SHALL NOT issue UPDATE or DELETE statements against `governance_audit_log`

### Requirement: Audit log queries
The repository SHALL provide: `query_audit_entries(user_id, start_time=None, end_time=None, event_type=None) -> list[GovernanceAuditLogEntry]`. Queries SHALL be filtered by user_id (required) and optionally by time range and event type. Results SHALL be ordered by timestamp ascending.

#### Scenario: Query by user and time range
- **WHEN** `query_audit_entries(1, start_time=t1, end_time=t2)` is called
- **THEN** only entries for user_id=1 within [t1, t2] SHALL be returned, ordered by timestamp

#### Scenario: Query by event type
- **WHEN** `query_audit_entries(1, event_type="reward_rejected")` is called
- **THEN** only entries with event_type="reward_rejected" for user_id=1 SHALL be returned

### Requirement: Appendix-only enforcement at ORM level
The repository SHALL include an append-only enforcement mechanism. This SHALL be implemented via SQLAlchemy event listener or check constraint that prevents UPDATE/DELETE operations on the `governance_audit_log` table.

#### Scenario: UPDATE blocked
- **WHEN** an application attempts to UPDATE a row in `governance_audit_log` via SQLAlchemy
- **THEN** the operation SHALL be rejected with an error

#### Scenario: DELETE blocked
- **WHEN** an application attempts to DELETE a row from `governance_audit_log` via SQLAlchemy
- **THEN** the operation SHALL be rejected with an error
