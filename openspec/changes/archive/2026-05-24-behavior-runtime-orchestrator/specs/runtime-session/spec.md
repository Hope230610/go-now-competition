## ADDED Requirements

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
