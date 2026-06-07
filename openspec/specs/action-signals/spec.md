## ADDED Requirements

### Requirement: Action lifecycle event types
The system SHALL accept the following new event types in the behavior event taxonomy: `navigation_opened`, `departure_started`, `arrival_confirmed`, `action_abandoned`, `return_after_action`, `delayed_reflection`. These events SHALL flow through the existing event ingestion pipeline.

#### Scenario: Navigation opened event accepted
- **WHEN** the frontend emits `navigation_opened` with action_session_id in event_data
- **THEN** the event is persisted to `UserBehaviorEvent` and dispatched to the orchestrator

#### Scenario: Departure started event accepted
- **WHEN** the frontend emits `departure_started` with action_session_id in event_data
- **THEN** the event is persisted and dispatched to the orchestrator

#### Scenario: Return after action event accepted
- **WHEN** the user reopens the app within 24h of an action session, and the frontend emits `return_after_action`
- **THEN** the event is persisted with the linked action_session_id

#### Scenario: Unknown action event type rejected
- **WHEN** the frontend emits an event with event_type not in the expanded taxonomy
- **THEN** the system returns `422 Unprocessable Entity`

### Requirement: Signal confidence levels
Each action lifecycle event SHALL carry a confidence level: `explicit` (user-tapped confirmation), `inferred` (time-based heuristic), or `low` (heuristic with weak evidence). Confidence SHALL be determined at event creation time.

#### Scenario: User tap produces explicit confidence
- **WHEN** a `departure_started` event is created from user tapping "已经出发了"
- **THEN** the event's confidence level is `explicit`

#### Scenario: Time-based inference produces inferred confidence
- **WHEN** an `arrival_confirmed` event is created because estimated travel time elapsed (no user tap)
- **THEN** the event's confidence level is `inferred`

#### Scenario: Weak heuristic produces low confidence
- **WHEN** a `return_after_action` event is created based on app reopen within 24h with no other signal
- **THEN** the event's confidence level is `low`

### Requirement: Recommendation lifecycle extension for action states
The recommendation lifecycle SHALL be extended with action-phase states: `NAVIGATING` (after navigation opened), `DEPARTED` (after departure confirmed), `ARRIVED` (after arrival confirmed), `ACTION_ABANDONED` (after abandonment). These states extend the existing `GENERATED → DELIVERED → ACTED_ON → COMPLETED` chain.

#### Scenario: Navigation opens advances lifecycle
- **WHEN** a `navigation_opened` event is ingested for a session with `status = ACTED_ON`
- **THEN** the recommendation `status` becomes `NAVIGATING`

#### Scenario: Departure confirms advances lifecycle
- **WHEN** a `departure_started` event is ingested
- **THEN** the recommendation `status` becomes `DEPARTED`

#### Scenario: Arrival advances lifecycle
- **WHEN** an `arrival_confirmed` event is ingested
- **THEN** the recommendation `status` becomes `ARRIVED`

#### Scenario: Abandonment records without downgrade
- **WHEN** an `action_abandoned` event is ingested
- **THEN** the recommendation `status` becomes `ACTION_ABANDONED`

#### Scenario: Reflection completes lifecycle
- **WHEN** a `delayed_reflection` event is ingested after `ARRIVED`
- **THEN** the recommendation `status` becomes `COMPLETED`

### Requirement: Action signal confidence aggregation
The orchestrator SHALL aggregate action signals with confidence weighting: `explicit` events weight at 1.0, `inferred` at 0.5, `low` at 0.2. Aggregated action confidence SHALL be stored as a signal in the user's behavioral profile.

#### Scenario: All explicit signals produce high aggregate
- **WHEN** a user has 3 action sessions all with `explicit` departure and arrival
- **THEN** the aggregated action activation signal is 1.0

#### Scenario: Mixed confidence produces weighted aggregate
- **WHEN** a user has 2 explicit and 1 inferred action signal
- **THEN** the aggregated action activation signal is (2x1.0 + 1x0.5) / 3 = 0.83

#### Scenario: Low-confidence-only user has minimal aggregate
- **WHEN** a user has only `low` confidence action signals
- **THEN** the aggregated action activation signal does not exceed 0.2

### Requirement: Action feedback does not create surveillance
The system SHALL NOT persist GPS coordinates, precise location traces, movement speed, or continuous location data from action sessions. Location data SHALL be limited to the destination coordinates provided at recommendation time.

#### Scenario: No location tracking during action
- **WHEN** an ActionSession is active (NAVIGATING or DEPARTED)
- **THEN** the system SHALL NOT request, store, or process any GPS or location tracking data

#### Scenario: Destination only at creation
- **WHEN** an ActionSession is created
- **THEN** only the destination latitude/longitude from the recommendation is stored; no origin or route data is captured
