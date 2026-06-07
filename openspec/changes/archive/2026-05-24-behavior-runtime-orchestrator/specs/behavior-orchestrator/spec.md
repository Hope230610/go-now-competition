## ADDED Requirements

### Requirement: Orchestrator owns the behavioral circulation lifecycle
The BehaviorRuntimeOrchestrator SHALL own the complete behavioral circulation loop: event intake → interpretation → signal extraction → longitudinal update → recovery/temporal modeling → outcome evaluation → governance validation → adaptive refresh → observability. No behavioral subsystem SHALL be invoked outside the orchestrator's stage pipeline.

#### Scenario: Post-event full circulation
- **WHEN** a user completes a behavior event (visit, save, dismiss, etc.)
- **THEN** the orchestrator SHALL dispatch a CirculationJob that progresses through all applicable stages in defined order, with each stage's output available as input to the next

#### Scenario: Post-session circulation
- **WHEN** a runtime session closes (idle timeout or explicit close)
- **THEN** the orchestrator SHALL dispatch a CirculationJob containing all session events for full circulation processing

#### Scenario: Stage isolation on failure
- **WHEN** a stage in the circulation pipeline fails after exhausting retries
- **THEN** subsequent stages SHALL still execute using stale/cached inputs, and the failed stage SHALL be marked as degraded

### Requirement: Deterministic job identity and deduplication
Each CirculationJob SHALL have a deterministic job_id derived from user_id, stage, and trigger event_id. Duplicate submissions with the same job_id SHALL be deduplicated — only the first submission creates a job.

#### Scenario: Duplicate event does not create duplicate jobs
- **WHEN** two identical behavior events are received within the deduplication window (5 minutes)
- **THEN** only one CirculationJob SHALL be created for each stage

#### Scenario: Distinct events create distinct jobs
- **WHEN** two different behavior events are received for the same user
- **THEN** each SHALL produce its own CirculationJob with a distinct job_id

### Requirement: Tier 1 synchronous pre-pipeline context loading
The orchestrator SHALL synchronously load the last-computed behavioral context before pipeline execution. This SHALL complete within 50ms (DB reads only, no computation). Loaded context includes: PreferenceProfile, RecoveryCycleProfile, TemporalProfile, and BehavioralRuntimeState.

#### Scenario: Pipeline receives behavioral context
- **WHEN** SpecBoundAIPipeline begins execution for a user with existing behavioral history
- **THEN** the PipelineContext SHALL contain a `behavioral_context` field populated with all loaded profiles

#### Scenario: Cold-start user receives empty context
- **WHEN** SpecBoundAIPipeline begins execution for a user with no behavioral history
- **THEN** the PipelineContext SHALL contain an empty `behavioral_context` with all profiles at default/empty state

### Requirement: Tier 2 asynchronous post-event circulation
The orchestrator SHALL process post-event circulation asynchronously, non-blocking to the API response. Circulation SHALL complete within 5 minutes under normal load. The API response SHALL return 202 Accepted for behavior events, with a `circulation_dispatched: true` flag.

#### Scenario: Event API returns immediately
- **WHEN** a behavior event is submitted via the events endpoint
- **THEN** the API SHALL return 202 Accepted within the normal response time, without waiting for circulation to complete

#### Scenario: Circulation completes in background
- **WHEN** a CirculationJob is dispatched
- **THEN** the orchestrator SHALL process all stages asynchronously, with each stage's results persisted when complete

### Requirement: Stage execution order
The orchestrator SHALL execute circulation stages in the following mandatory order: intake → interpretation → signal_extraction → longitudinal_update → recovery_update → temporal_update → outcome_evaluation → reality_alignment → governance_validation → adaptive_refresh → observability. Stages MAY be skipped if their input conditions are not met, but the order SHALL NOT be rearranged.

#### Scenario: Governance validation always runs before adaptive refresh
- **WHEN** all preceding stages complete successfully
- **THEN** governance_validation SHALL execute before adaptive_refresh; adaptive_refresh SHALL NOT apply any mutations until governance_validation passes

#### Scenario: Observation-only stages never block
- **WHEN** the observability stage encounters an error
- **THEN** the error SHALL be logged but SHALL NOT cause the circulation run to fail

### Requirement: Bounded adaptive state updates
All adaptive state updates produced by the orchestrator SHALL be bounded: per-session delta limit of 0.15 per signal, damping factor of 0.5 after 3+ transitions in 24h, and long-term signal confidence capped at 0.8 maximum.

#### Scenario: Signal update respects delta limit
- **WHEN** signal extraction computes a value change of 0.25 for a signal
- **THEN** the applied change SHALL be clamped to 0.15

#### Scenario: Damping activates after rapid transitions
- **WHEN** a user's behavioral runtime state has transitioned 4 times in the last 24 hours
- **THEN** all subsequent state updates SHALL be multiplied by the damping factor (0.5) until transition frequency drops below 3 per 24h

### Requirement: Cold-start ramp for longitudinal influence
For users with fewer than 10 sessions, the longitudinal influence SHALL be linearly scaled from 0.0 (session 1) to 1.0 (session 10). This prevents sparse data from dominating scoring decisions.

#### Scenario: Third-session user has reduced longitudinal influence
- **WHEN** the orchestrator computes longitudinal scoring adjustment for a user with 3 completed sessions
- **THEN** longitudinal influence SHALL be 0.3 (3/10)

#### Scenario: Experienced user has full longitudinal influence
- **WHEN** the orchestrator computes longitudinal scoring adjustment for a user with 12 completed sessions
- **THEN** longitudinal influence SHALL be 1.0

### Requirement: Orchestrator does not make LLM calls
The orchestrator's own logic SHALL be entirely rule-based. LLM calls remain exclusively in the recommendation pipeline steps (scenario reasoning, expression generation, motivation message). The orchestrator SHALL NOT introduce new latency from AI inference.

#### Scenario: All orchestration stages complete without LLM calls
- **WHEN** a CirculationJob processes through all stages
- **THEN** no stage SHALL invoke the Gemini API or any external LLM endpoint

### Requirement: Behavioral runtime state machine
The orchestrator SHALL maintain a BehavioralRuntimeState per user with typed states: exploration, recovery, hesitation, overload, repetition_risk, emotional_drift, frozen, validation_needed, intervention_cooldown. Transitions SHALL be deterministic based on defined conditions. The state machine SHALL enforce a minimum interval of 15 minutes between transitions (governance overrides excepted).

#### Scenario: State transitions are recorded
- **WHEN** the behavioral runtime state transitions from one state to another
- **THEN** the orchestrator SHALL persist the transition with: previous_state, new_state, trigger_reason, timestamp, and damping_factor

#### Scenario: Transition frequency limit enforced
- **WHEN** a transition is requested but the last transition occurred less than 15 minutes ago
- **THEN** the transition SHALL be deferred unless it is a governance override

### Requirement: Failure recovery strategy
When a circulation stage fails, the orchestrator SHALL: (1) retry up to the stage's max_attempts with exponential backoff, (2) after exhausting retries, mark the stage as degraded and continue with stale inputs, (3) log the failure with full context for debugging, (4) if governance_validation fails, block adaptive_refresh entirely and use stale state for the next session.

#### Scenario: Transient DB error during signal extraction
- **WHEN** signal_extraction fails with a database connection error on attempt 1
- **THEN** the orchestrator SHALL retry after 1 second

#### Scenario: Persistent failure marks stage degraded
- **WHEN** signal_extraction fails on all 3 retry attempts
- **THEN** the stage SHALL be marked as degraded, subsequent stages SHALL use stale signal data, and the failure SHALL be logged with trace_id
