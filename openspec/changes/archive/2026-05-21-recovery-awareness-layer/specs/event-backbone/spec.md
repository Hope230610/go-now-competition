## MODIFIED Requirements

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

### Requirement: Event ingestion endpoint
The system SHALL expose `POST /api/v1/sessions/{session_id}/events` to accept behavioral events from the frontend.

#### Scenario: Successful event ingestion
- **WHEN** frontend sends `POST /sessions/{id}/events` with `event_type: "recommendation_delivered"`
- **THEN** system creates an `InteractionLog` row with the event type, session_id, and event_data, and returns `202 Accepted`

#### Scenario: Invalid event type
- **WHEN** frontend sends an event with `event_type` not in the allowed taxonomy
- **THEN** system returns `422 Unprocessable Entity` with validation error

#### Scenario: Session not found
- **WHEN** frontend sends an event for a non-existent session_id
- **THEN** system returns `404 Not Found`

### Recommendation lifecycle update on delivery
The system SHALL update `Recommendation.status` to `DELIVERED` and set `delivered_at` when a `recommendation_delivered` event is recorded.

#### Scenario: First delivery event updates recommendation
- **WHEN** a `recommendation_delivered` event is ingested for a session whose recommendation has `status = GENERATED`
- **THEN** the recommendation's `status` becomes `DELIVERED` and `delivered_at` is set to the event timestamp

#### Scenario: Duplicate delivery event is idempotent
- **WHEN** a second `recommendation_delivered` event is ingested for the same session
- **THEN** the recommendation status and timestamps remain unchanged

### Recommendation lifecycle update on click
The system SHALL update `Recommendation.status` to `ACTED_ON` and set `acted_at` when a `recommendation_clicked` event is recorded.

#### Scenario: Click event updates recommendation
- **WHEN** a `recommendation_clicked` event is ingested for a session
- **THEN** the recommendation's `status` becomes `ACTED_ON` and `acted_at` is set to the event timestamp

#### Scenario: Click does not downgrade from COMPLETED
- **WHEN** a `recommendation_clicked` event is ingested for a session whose recommendation already has `status = COMPLETED`
- **THEN** the recommendation status remains `COMPLETED`

### Event taxonomy restriction
The system SHALL only accept 3 event types: `recommendation_delivered`, `recommendation_clicked`, `feedback_submitted`.

#### Scenario: Allowed event types accepted
- **WHEN** event_type is one of the 3 allowed types
- **THEN** the event is processed normally

#### Scenario: Unknown event type rejected
- **WHEN** event_type is not in the allowed taxonomy
- **THEN** the request is rejected with a validation error

### Frontend event emission
The frontend SHALL emit `recommendation_delivered` when the Result page mounts and `recommendation_clicked` when the user taps the primary action button.

#### Scenario: Delivered event on mount
- **WHEN** the Result page renders with a valid session_id and recommendations
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "recommendation_delivered"`

#### Scenario: Clicked event on button tap
- **WHEN** the user taps the primary action button on the Result page
- **THEN** the frontend sends `POST /sessions/{id}/events` with `event_type: "recommendation_clicked"`

#### Scenario: Event failure does not block UI
- **WHEN** an event emission HTTP call fails
- **THEN** the user interface continues normally with no error shown

### Frontend session identity persistence
The frontend SHALL store `session_id` from the analyze response in Zustand state and persist it across page navigation within the same session.

#### Scenario: Session ID stored after analyze
- **WHEN** the analyze API response returns with a `session_id`
- **THEN** the frontend stores `session_id` in the Zustand store

#### Scenario: Session ID available on Result page
- **WHEN** the user navigates from Analysis to Result page
- **THEN** the `session_id` is accessible in the store for event emission
