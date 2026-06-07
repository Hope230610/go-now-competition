## ADDED Requirements

### Requirement: Runtime event schema
All behavioral events processed by the runtime SHALL conform to a `RuntimeEvent` Pydantic model with fields: `event_type` (str), `user_id` (int), `action_session_id` (str | None), `emotion_session_id` (str | None), `payload` (dict), `timestamp` (datetime), `source` (str — one of "frontend", "scheduler", "kernel", "governance").

#### Scenario: Valid event accepted
- **WHEN** a RuntimeEvent is created with all required fields
- **THEN** validation SHALL pass and the event SHALL be processable

#### Scenario: Missing required field rejected
- **WHEN** a RuntimeEvent is created without `event_type`
- **THEN** Pydantic validation SHALL raise an error

### Requirement: Event type taxonomy
The runtime SHALL accept the following behavioral event types beyond the existing event-backbone taxonomy: `hesitation_detected`, `reentry_prompted`, `disengagement_signal`, `recovery_signal`, `phase_transition`. These are kernel-internal events not emitted by the frontend.

#### Scenario: Kernel emits hesitation_detected
- **WHEN** the behavioral phase transitions to HESITATING
- **THEN** the kernel SHALL emit a `hesitation_detected` RuntimeEvent with source="kernel"

#### Scenario: Scheduler emits reentry_prompted
- **WHEN** the intervention scheduler dispatches a reentry prompt
- **THEN** it SHALL emit a `reentry_prompted` RuntimeEvent with source="scheduler"

#### Scenario: Unknown event type rejected
- **WHEN** a RuntimeEvent has an event_type not in the taxonomy
- **THEN** the dispatch SHALL reject the event with a validation error

### Requirement: Event dispatch to kernel
RuntimeEvents SHALL be dispatched to the BehaviorRuntimeKernel via `kernel.dispatch(event: RuntimeEvent)`. The kernel SHALL resolve the appropriate handler based on event_type and execute it synchronously within the current async context.

#### Scenario: Event dispatched to handler
- **WHEN** `kernel.dispatch()` is called with a `hesitation_detected` event
- **THEN** the kernel SHALL invoke the registered handler for `hesitation_detected`

#### Scenario: No handler for event type
- **WHEN** `kernel.dispatch()` is called with an event_type that has no registered handler
- **THEN** the event SHALL be logged as unhandled and silently dropped (no error raised)

### Requirement: Event dispatch non-blocking to API
Event dispatch from route handlers SHALL be non-blocking. The kernel SHALL use `asyncio.create_task()` for event processing so the API response is not delayed by event handling.

#### Scenario: API returns before event processing completes
- **WHEN** a route handler dispatches a RuntimeEvent via the kernel
- **THEN** the API response SHALL return without waiting for event handler completion

#### Scenario: Event processing failure logged
- **WHEN** an event handler raises an exception
- **THEN** the exception SHALL be logged with event_type, user_id, and error details, but SHALL NOT propagate to the API response

### Requirement: Backward compatibility with event-backbone
The runtime event system SHALL NOT replace the existing event-backbone ingestion endpoint (`POST /api/v1/sessions/{session_id}/events`). Frontend events continue to flow through the existing endpoint. The runtime event system handles kernel-internal and scheduler-internal events only.

#### Scenario: Frontend events use existing endpoint
- **WHEN** the frontend emits `recommendation_clicked`
- **THEN** it SHALL continue to use `POST /sessions/{id}/events`, not the kernel dispatch

#### Scenario: Kernel events use kernel dispatch
- **WHEN** the kernel detects a phase transition
- **THEN** it SHALL use `kernel.dispatch()`, not the event-backbone endpoint
