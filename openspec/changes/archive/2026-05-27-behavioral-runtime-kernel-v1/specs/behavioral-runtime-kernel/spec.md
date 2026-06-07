## ADDED Requirements

### Requirement: Runtime kernel initialization
The BehaviorRuntimeKernel SHALL initialize with a stage registry mapping ActionState transitions to ordered lists of pipeline stages. The kernel SHALL be a singleton-per-process instance accessible from route handlers and background tasks.

#### Scenario: Kernel registers on application startup
- **WHEN** the FastAPI application starts
- **THEN** a single BehaviorRuntimeKernel instance SHALL be created and registered in app.state

#### Scenario: Kernel has stage mappings for all ActionState transitions
- **WHEN** the kernel initializes
- **THEN** it SHALL have stage mappings for at least: NAVIGATING→DEPARTED, DEPARTED→ARRIVED, DEPARTED→ABANDONED, ARRIVED→REFLECTED, ARRIVED→ABANDONED

### Requirement: Transition-driven stage execution
When an ActionSession transitions between states, the kernel SHALL resolve and execute the ordered list of stages for that transition. Each stage SHALL receive the ActionSession, the database session, and a context dict carrying intermediate results.

#### Scenario: NAVIGATING→DEPARTED triggers signal collection
- **WHEN** an ActionSession transitions from NAVIGATING to DEPARTED
- **THEN** the kernel SHALL execute the signal_collection stage with the session

#### Scenario: ARRIVED→REFLECTED triggers full closure pipeline
- **WHEN** an ActionSession transitions from ARRIVED to REFLECTED
- **THEN** the kernel SHALL execute: signal_collection → rrs_scoring → behavioral_classification, in order

#### Scenario: ABANDONED triggers closure pipeline
- **WHEN** an ActionSession transitions to ABANDONED
- **THEN** the kernel SHALL execute the same closure pipeline as REFLECTED

### Requirement: Stage context passing
Each stage SHALL receive a mutable context dict. Stages SHALL write their results into context under a namespaced key (e.g., `context["signal_vector"]`, `context["rrs_result"]`). Subsequent stages in the same transition SHALL read from this context.

#### Scenario: RRS scorer reads signal vector from context
- **WHEN** the rrs_scoring stage executes after signal_collection
- **THEN** it SHALL read `context["signal_vector"]` produced by the prior stage

#### Scenario: Empty context on first stage
- **WHEN** the first stage of a transition executes
- **THEN** the context dict SHALL be empty except for `action_session_id` and `user_id`

### Requirement: Non-blocking stage execution
Signal collection and scoring stages SHALL execute as fire-and-forget background tasks. State transition persistence and outcome evaluation SHALL execute synchronously. Stage failures SHALL not prevent the API response from returning.

#### Scenario: Signal collection failure does not block response
- **WHEN** the signal_collection stage raises an exception during NAVIGATING→DEPARTED
- **THEN** the exception SHALL be logged and the API response SHALL return normally

#### Scenario: Outcome evaluation is synchronous
- **WHEN** the outcome_evaluation stage executes during ARRIVED→REFLECTED
- **THEN** the API response SHALL wait for outcome evaluation to complete

### Requirement: Kernel does not make LLM calls
The BehaviorRuntimeKernel and all stages it executes SHALL be entirely rule-based. LLM calls remain in the recommendation pipeline only.

#### Scenario: No LLM calls during transition
- **WHEN** any stage executes via the kernel
- **THEN** no Gemini API or external LLM endpoint SHALL be called

### Requirement: Observability integration
Every kernel stage execution SHALL emit a structured log event via structlog with: stage name, action_session_id, duration_ms, success/failure, and error details if failed.

#### Scenario: Stage execution logged
- **WHEN** any stage executes successfully
- **THEN** a structlog event `runtime.stage.executed` SHALL be emitted with stage name, session ID, and duration

#### Scenario: Stage failure logged
- **WHEN** any stage raises an exception
- **THEN** a structlog event `runtime.stage.failed` SHALL be emitted with stage name, session ID, error type, and error message
