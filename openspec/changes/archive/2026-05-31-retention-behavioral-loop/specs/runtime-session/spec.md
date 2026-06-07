## MODIFIED Requirements

### Requirement: RuntimeSession creation
The system SHALL create a RuntimeSession when an identity makes a request and has no active RuntimeSession. The session count SHALL be incremented and made available for cold-start detection in the pipeline.

#### Scenario: First request creates session
- **WHEN** an identity with no active RuntimeSession sends a request
- **THEN** the system creates a new RuntimeSession with `is_active=true`, `started_at=now`, `emotion_sessions_count=0`

#### Scenario: Session injected into request context
- **WHEN** a RuntimeSession is created or found active
- **THEN** `request.state.runtime_session` contains the RuntimeSession object

#### Scenario: Cold-start detection via session count
- **WHEN** the RuntimeSession's `emotion_sessions_count` is <= 3 and no `BehaviorState` exists for the user
- **THEN** the pipeline SHALL flag `is_cold_start: true` in the PipelineContext for downstream cold-start behavior selection

### Requirement: Post-session circulation dispatch
When a runtime session closes (idle timeout or explicit close), the session lifecycle SHALL dispatch a CirculationJob to the orchestrator containing all behavior events from the session. This replaces the current fire-and-forget post-pipeline operations (observatory health check, drift snapshots) with a structured orchestration flow.

#### Scenario: Session idle timeout triggers circulation
- **WHEN** a RuntimeSession closes due to 60-minute idle timeout
- **THEN** a CirculationJob SHALL be dispatched to the orchestrator with all session events

#### Scenario: Explicit session close triggers circulation
- **WHEN** a service explicitly closes a RuntimeSession
- **THEN** a CirculationJob SHALL be dispatched to the orchestrator with all session events

#### Scenario: Session with no behavior events dispatches minimal circulation
- **WHEN** a session closes with no behavior events recorded
- **THEN** a CirculationJob SHALL still be dispatched with the session metadata (for temporal and recovery updates)

#### Scenario: Return session detection on session creation
- **WHEN** a new RuntimeSession is created for a user who had a previous `session_started` event within 7 days
- **THEN** the system SHALL record a `return_session` event with `days_since_last_session` and `previous_session_id` in the event data
