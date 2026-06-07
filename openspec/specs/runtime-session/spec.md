## ADDED Requirements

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

### Requirement: Pre-pipeline orchestration hook
The runtime session lifecycle SHALL include a pre-pipeline orchestration hook. Before SpecBoundAIPipeline executes, the orchestrator SHALL synchronously load behavioral context (PreferenceProfile, RecoveryCycleProfile, TemporalProfile, BehavioralRuntimeState) and inject it into the PipelineContext. This hook SHALL complete within 50ms.

#### Scenario: Session triggers behavioral context loading
- **WHEN** the runtime session is resolved for a request that will invoke the recommendation pipeline
- **THEN** the orchestrator SHALL load the user's last-computed behavioral profiles and inject them into PipelineContext.behavioral_context

#### Scenario: Cold-start session receives empty context
- **WHEN** the runtime session is resolved for a user with no behavioral history
- **THEN** the orchestrator SHALL inject empty default profiles into PipelineContext.behavioral_context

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

### Requirement: Behavior control None-safety
The pipeline behavior control steps SHALL handle None values from partial emotion analysis without crashing. All arithmetic on emotion output fields SHALL use safe defaults when values are absent.

#### Scenario: Probability estimation survives None intensity
- **WHEN** `emotion_out.intensity` is None and `emotion_out.valence` is 0.3
- **THEN** the pipeline SHALL use a neutral default intensity (0.5) for behavior probability estimation and continue without fallback

#### Scenario: Intervention dial survives None emotion fields
- **WHEN** `emotion_out.intensity` is None and `emotion_out.valence` is None
- **THEN** the pipeline SHALL pass safe default values (intensity=0.5, valence=0.0) to `intervention_dial.calibrate()` and produce a valid `InterventionProfile`

#### Scenario: Behavior state None does not crash pipeline
- **WHEN** `context.user_behavior_state` is None (cold-start user)
- **THEN** the pipeline SHALL use cold-start defaults for behavior probability and intervention, and continue to recommendation generation

### Requirement: Intervention dial defense-in-depth
The `calibrate()` function in `intervention_dial.py` SHALL treat None parameter values as their neutral defaults at function entry, regardless of what the caller provides.

#### Scenario: None strength defaults to moderate
- **WHEN** `calibrate()` is called with `policy.strength=None`
- **THEN** the function SHALL use strength=0.5 as the baseline before applying policy-specific adjustments

#### Scenario: None emotion parameters use neutral defaults
- **WHEN** `calibrate()` is called with `emotion_intensity=None` and `emotion_valence=None`
- **THEN** the function SHALL use emotion_intensity=0.5 and emotion_valence=0.0 as defaults
