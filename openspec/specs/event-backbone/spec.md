## Requirements

### Requirement: Event ingestion endpoint
The system SHALL expose `POST /api/v1/sessions/{session_id}/events` to accept behavioral events from the frontend. User identity SHALL be resolved from middleware-injected `request.state.user_id`.

#### Scenario: Successful event ingestion
- **WHEN** frontend sends `POST /sessions/{id}/events` with `event_type: "recommendation_delivered"`
- **THEN** system creates an `InteractionLog` row with the event type, session_id, and event_data, and returns `202 Accepted`

#### Scenario: Invalid event type
- **WHEN** frontend sends an event with `event_type` not in the allowed taxonomy
- **THEN** system returns `422 Unprocessable Entity` with validation error

#### Scenario: Session not found
- **WHEN** frontend sends an event for a non-existent session_id
- **THEN** system returns `404 Not Found`

### Requirement: Recommendation lifecycle update on delivery
The system SHALL update `Recommendation.status` to `DELIVERED` and set `delivered_at` when a `recommendation_delivered` event is recorded.

#### Scenario: First delivery event updates recommendation
- **WHEN** a `recommendation_delivered` event is ingested for a session whose recommendation has `status = GENERATED`
- **THEN** the recommendation's `status` becomes `DELIVERED` and `delivered_at` is set to the event timestamp

#### Scenario: Duplicate delivery event is idempotent
- **WHEN** a second `recommendation_delivered` event is ingested for the same session
- **THEN** the recommendation status and timestamps remain unchanged

### Requirement: Recommendation lifecycle update on click
The system SHALL update `Recommendation.status` to `ACTED_ON` and set `acted_at` when a `recommendation_clicked` event is recorded. Subsequent action lifecycle events SHALL advance the status through action-phase states: `NAVIGATING` → `DEPARTED` → `ARRIVED` / `ACTION_ABANDONED` → `COMPLETED`.

#### Scenario: Click event updates recommendation
- **WHEN** a `recommendation_clicked` event is ingested for a session
- **THEN** the recommendation's `status` becomes `ACTED_ON` and `acted_at` is set to the event timestamp

#### Scenario: Click does not downgrade from COMPLETED
- **WHEN** a `recommendation_clicked` event is ingested for a session whose recommendation already has `status = COMPLETED`
- **THEN** the recommendation status remains `COMPLETED`

#### Scenario: Navigation event advances to NAVIGATING
- **WHEN** a `navigation_opened` event is ingested for a session with `status = ACTED_ON`
- **THEN** the recommendation `status` becomes `NAVIGATING`

#### Scenario: Action abandoned records status
- **WHEN** an `action_abandoned` event is ingested for a session
- **THEN** the recommendation `status` becomes `ACTION_ABANDONED`

### Requirement: Event taxonomy restriction
The system SHALL accept the following event types: `recommendation_delivered`, `recommendation_clicked`, `feedback_submitted`, `place_collected`, `place_uncollected`, `result_page_viewed`, `scroll_back_detected`, `text_selection_detected`, `navigation_opened`, `departure_started`, `arrival_confirmed`, `action_abandoned`, `return_after_action`, `delayed_reflection`. The first 8 are existing behavioral and experiment events; the last 6 are action lifecycle events.

#### Scenario: Allowed event types accepted
- **WHEN** event_type is one of the 14 allowed types
- **THEN** the event is processed normally

#### Scenario: Unknown event type rejected
- **WHEN** event_type is not in the allowed taxonomy
- **THEN** the request is rejected with a validation error

### Requirement: Frontend event emission
The frontend SHALL emit `recommendation_delivered` when the Result page mounts and `recommendation_clicked` when the user taps the primary action button. Additionally, the frontend SHALL emit `result_page_viewed`, `scroll_back_detected`, and `text_selection_detected` for experiment behavioral tracking.

#### Scenario: Delivered event on mount
- **WHEN** the Result page renders with a valid session_id and recommendations
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "recommendation_delivered"`

#### Scenario: Clicked event on button tap
- **WHEN** the user taps the primary action button on the Result page
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "recommendation_clicked"`

#### Scenario: Page view event on mount
- **WHEN** the Result page renders with valid recommendations
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "result_page_viewed"` and `event_data`: `{"viewed_at": "<ISO timestamp>"}`

#### Scenario: Event failure does not block UI
- **WHEN** an event emission HTTP call fails
- **THEN** the user interface continues normally with no error shown

### Requirement: Frontend session identity persistence
The frontend SHALL store `session_id` from the analyze response in Zustand state and persist it across page navigation within the same session.

#### Scenario: Session ID stored after analyze
- **WHEN** the analyze API response returns with a `session_id`
- **THEN** the frontend stores `session_id` in the Zustand store

#### Scenario: Session ID available on Result page
- **WHEN** the user navigates from Analysis to Result page
- **THEN** the `session_id` is accessible in the store for event emission

### Requirement: Recommendation context persistence
The system SHALL persist recommendation context metadata in `RecommendationItem.metadata_` JSONB when a recommendation is created. The metadata snapshot SHALL include `location_name`, `activity_type`, `estimated_duration`, and `space_archetype` when available from the pipeline output, in addition to the existing `arch_scores`.

#### Scenario: Context persisted on recommendation creation
- **WHEN** the pipeline generates a recommendation with `location_name: "滨江公园"`, `activity_type: "散步"`, `estimated_duration: 40`
- **THEN** the `RecommendationItem.metadata_` field contains `{"location_name": "滨江公园", "activity_type": "散步", "estimated_duration": 40, "space_archetype": "park", "arch_scores": {...}}`

#### Scenario: Missing context fields degrade gracefully
- **WHEN** the pipeline generates a recommendation without `location_name` (e.g., fallback path)
- **THEN** the `RecommendationItem.metadata_` field contains `{"location_name": null, "activity_type": null, "estimated_duration": null, "space_archetype": null, "arch_scores": {...}}`

#### Scenario: Existing arch_scores preserved
- **WHEN** recommendation context is persisted alongside existing arch_scores
- **THEN** both `arch_scores` and the new context fields coexist in the same metadata_ JSONB object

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
