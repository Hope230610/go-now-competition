## Requirements

### Requirement: Post-event full circulation
The BehaviorRuntimeOrchestrator SHALL own the complete behavioral circulation loop, including action lifecycle events. When a user completes an action event (navigation_opened, departure_started, arrival_confirmed, action_abandoned, return_after_action, delayed_reflection), the orchestrator SHALL dispatch a CirculationJob that progresses through all applicable stages, with action signal extraction and outcome evaluation included. In v1, the BehaviorRuntimeKernel SHALL handle the action-lifecycle subset of this pipeline (signal_collection → rrs_scoring → behavioral_classification) while the full 11-stage CirculationJob remains a future expansion target.

#### Scenario: Post-action full circulation
- **WHEN** a user completes an action lifecycle event (e.g., arrival_confirmed)
- **THEN** the BehaviorRuntimeKernel SHALL execute its registered stage pipeline for that transition (signal_collection → rrs_scoring → behavioral_classification). The full CirculationJob 11-stage pipeline SHALL be implemented in a future change.

#### Scenario: Action events produce action confidence signals
- **WHEN** the signal_extraction stage processes an action event with confidence level `explicit`
- **THEN** the extracted signal SHALL be weighted at 1.0 and contribute to the user's action activation profile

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
The orchestrator SHALL execute circulation stages in the following mandatory order: intake → interpretation → signal_extraction → longitudinal_update → recovery_update → temporal_update → outcome_evaluation → reality_alignment → governance_validation → adaptive_refresh → observability. Action events SHALL flow through the same stage pipeline without special routing.

#### Scenario: Action events use standard pipeline
- **WHEN** a `departure_started` event triggers circulation
- **THEN** the event progresses through all 11 stages in standard order; the signal_extraction stage extracts action confidence, and outcome_evaluation checks action completion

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
The orchestrator SHALL maintain a BehavioralRuntimeState per user with typed states. Action-phase state transitions SHALL be incorporated: `action_completed` SHALL contribute to recovery/positive state transitions, and `action_abandoned` SHALL be evaluated as a potential signal for hesitation or overload states. The BehavioralPhase overlay (EXPLORING/HESITATING/REENTRY/DISENGAGED/RECOVERING) SHALL serve as the v1 implementation of this state machine, stored in ActionSession.metadata_.

#### Scenario: Action completion contributes to positive state
- **WHEN** the outcome_evaluation stage processes an `arrival_confirmed` or `delayed_reflection` event
- **THEN** the behavioral runtime state MAY transition toward RECOVERING, subject to existing transition rules and cooldown

#### Scenario: Repeated abandonment triggers hesitation evaluation
- **WHEN** the outcome_evaluation stage processes the 2nd `action_abandoned` event within 7 days
- **THEN** the state machine SHALL evaluate whether the user should transition to HESITATING phase

#### Scenario: State transitions are recorded
- **WHEN** the BehavioralPhase transitions from one phase to another
- **THEN** the transition SHALL be recorded in `ActionSession.metadata_["phase_history"]` with previous_phase, new_phase, trigger_reason, and timestamp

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
