## ADDED Requirements

### Requirement: ORM immutable mixin
The system SHALL provide an `ImmutableRecordMixin` SQLAlchemy mixin class. Models inheriting this mixin SHALL raise `ImmutableRecordError` on any UPDATE or DELETE operation attempted via the ORM session. INSERT operations SHALL proceed normally.

#### Scenario: INSERT succeeds on immutable model
- **WHEN** a new row is inserted into a model with ImmutableRecordMixin
- **THEN** the INSERT SHALL succeed without error

#### Scenario: UPDATE blocked on immutable model
- **WHEN** an UPDATE is attempted on an existing row of a model with ImmutableRecordMixin
- **THEN** the ORM SHALL raise `ImmutableRecordError` before the SQL is executed

#### Scenario: DELETE blocked on immutable model
- **WHEN** a DELETE is attempted on an existing row of a model with ImmutableRecordMixin
- **THEN** the ORM SHALL raise `ImmutableRecordError` before the SQL is executed

### Requirement: GovernanceAuditLogEntry is immutable
The `GovernanceAuditLogEntry` model SHALL inherit `ImmutableRecordMixin`. Once a governance audit entry is written, it SHALL NOT be modifiable or deletable via any ORM operation. Direct SQL (bypassing ORM) is explicitly NOT supported for modification.

#### Scenario: Audit entry creation
- **WHEN** a governance audit event occurs
- **THEN** the entry SHALL be inserted into `governance_audit_log` and become immutable immediately

#### Scenario: Audit entry cannot be updated
- **WHEN** any code path attempts to update a `GovernanceAuditLogEntry` row
- **THEN** `ImmutableRecordError` SHALL be raised

### Requirement: Database-level immutability defense
The `governance_audit_log` table SHALL have a PostgreSQL UPDATE/DELETE trigger as a secondary defense layer. The trigger SHALL raise an exception if any UPDATE or DELETE statement targets the table, regardless of whether the ORM mixin was bypassed.

#### Scenario: Trigger blocks direct SQL update
- **WHEN** a raw SQL UPDATE statement targets `governance_audit_log`
- **THEN** the PostgreSQL trigger SHALL raise an exception and roll back the transaction

#### Scenario: Trigger blocks direct SQL delete
- **WHEN** a raw SQL DELETE statement targets `governance_audit_log`
- **THEN** the PostgreSQL trigger SHALL raise an exception and roll back the transaction

### Requirement: ImmutableRecordError is typed
`ImmutableRecordError` SHALL be a custom exception class inheriting from `RuntimeError`. It SHALL carry the model name, operation attempted (UPDATE/DELETE), and primary key of the targeted row.

#### Scenario: Error carries context
- **WHEN** `ImmutableRecordError` is raised for an UPDATE attempt
- **THEN** the exception SHALL contain the model class name, operation="UPDATE", and the row's primary key value

### Requirement: Audit append is the only write path
The `governance_audit_log` table SHALL only accept INSERT operations. No service, repository, or utility SHALL attempt UPDATE or DELETE on this table. The only mutation path is `GovernanceRepository.append_audit_entry()` and `GovernanceRepository.append_audit_entries()`.

#### Scenario: All audit writes go through repository
- **WHEN** any governance audit entry is written
- **THEN** it SHALL go through `GovernanceRepository.append_audit_entry()` or `append_audit_entries()`
