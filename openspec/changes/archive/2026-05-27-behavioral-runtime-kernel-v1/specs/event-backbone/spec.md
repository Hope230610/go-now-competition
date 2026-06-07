## ADDED Requirements

### Requirement: Kernel-internal event types
The event taxonomy SHALL be extended with kernel-internal event types: `hesitation_detected`, `reentry_prompted`, `disengagement_signal`, `recovery_signal`, `phase_transition`. These events are emitted by the BehaviorRuntimeKernel and intervention_scheduler, not by the frontend. They SHALL NOT be accepted via the `POST /sessions/{id}/events` endpoint.

#### Scenario: Kernel events not accepted via HTTP endpoint
- **WHEN** a request to `POST /sessions/{id}/events` contains `event_type: "hesitation_detected"`
- **THEN** the endpoint SHALL return 422 Unprocessable Entity

#### Scenario: Kernel events dispatched internally
- **WHEN** the kernel detects a phase transition
- **THEN** it SHALL dispatch a `phase_transition` event via `kernel.dispatch()`, not via HTTP

### Requirement: Event source tracking
All events processed by the system SHALL carry a `source` field indicating origin: `frontend` (from HTTP endpoint), `scheduler` (from intervention_scheduler), `kernel` (from BehaviorRuntimeKernel), `governance` (from governance enforcer). The source field SHALL be recorded in event logs for audit traceability.

#### Scenario: Frontend event has frontend source
- **WHEN** an event arrives via `POST /sessions/{id}/events`
- **THEN** the source SHALL be recorded as `frontend`

#### Scenario: Scheduler event has scheduler source
- **WHEN** the intervention_scheduler emits an event
- **THEN** the source SHALL be recorded as `scheduler`
