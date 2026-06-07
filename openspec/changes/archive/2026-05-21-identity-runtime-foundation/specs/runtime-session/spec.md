## ADDED Requirements

### Requirement: RuntimeSession creation
The system SHALL create a RuntimeSession when an identity makes a request and has no active RuntimeSession.

#### Scenario: First request creates session
- **WHEN** an identity with no active RuntimeSession sends a request
- **THEN** the system creates a new RuntimeSession with `is_active=true`, `started_at=now`, `emotion_sessions_count=0`

#### Scenario: Session injected into request context
- **WHEN** a RuntimeSession is created or found active
- **THEN** `request.state.runtime_session` contains the RuntimeSession object

### Requirement: RuntimeSession idle timeout
The system SHALL auto-close a RuntimeSession after 60 minutes of inactivity.

#### Scenario: Request within idle window
- **WHEN** an identity sends a request and has an active RuntimeSession with `last_active_at` within 60 minutes
- **THEN** the system returns the existing RuntimeSession and updates `last_active_at`

#### Scenario: Request after idle timeout
- **WHEN** an identity sends a request and has an active RuntimeSession with `last_active_at` older than 60 minutes
- **THEN** the system sets the old session to `is_active=false`, creates a new RuntimeSession, and injects the new session

### Requirement: RuntimeSession is read-only in middleware
The middleware SHALL NOT write to the database when resolving RuntimeSession.

#### Scenario: Middleware resolves session
- **WHEN** the middleware processes a request
- **THEN** it reads the active RuntimeSession via a SELECT query and injects it into `request.state`, but does not UPDATE or INSERT

#### Scenario: Session mutation in service layer
- **WHEN** a service needs to update RuntimeSession (extend, close, increment count)
- **THEN** the service SHALL perform the DB write explicitly
