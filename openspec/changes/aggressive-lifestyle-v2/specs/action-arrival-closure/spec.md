## ADDED Requirements

### Requirement: Arrival confirmation UI
The frontend Result page SHALL display an arrival confirmation prompt when the user returns from map navigation with an active action session in DEPARTED state.

#### Scenario: Arrival prompt on return
- **WHEN** the user returns to the app with `actionSession.action_state === 'DEPARTED'`
- **THEN** the page shows a warm prompt: "到了吗？告诉我一声就好" with "到了" and "还没到" buttons

#### Scenario: Confirm arrival
- **WHEN** the user taps "到了"
- **THEN** the frontend calls `PATCH /action/{id}` with `target_state: 'ARRIVED'` and fires `trackArrivalConfirmed` event

#### Scenario: Not yet arrived
- **WHEN** the user taps "还没到"
- **THEN** the prompt dismisses and the action session remains in DEPARTED state

### Requirement: Arrival triggers behavior update
The backend SHALL automatically trigger a behavior model update when an arrival confirmation is received. The update SHALL run through the existing BehaviorAggregator to recompute UserBehaviorState.

#### Scenario: Arrival event triggers recomputation
- **WHEN** `PATCH /action/{id}` transitions to ARRIVED state
- **THEN** the backend emits a `arrival_confirmed` behavior event and triggers `BehaviorAggregator.compute(user_id)` to update UserBehaviorState with the new success signal

#### Scenario: Arrival updates success signal
- **WHEN** a user confirms arrival for a recommendation
- **THEN** the UserBehaviorState's `success_signal` (rolling success rate) is updated, `momentum` is recalculated, and the behavioral trajectory is appended

### Requirement: Post-arrival reflection prompt
After arrival confirmation, the frontend SHALL offer an optional reflection prompt using the existing `ReflectionPrompt` component.

#### Scenario: Reflection offered after arrival
- **WHEN** the user confirms arrival
- **THEN** a `ReflectionPrompt` component appears below the arrival confirmation with 4 emotion options (happy/neutral/nothing/tired) and optional text input

#### Scenario: Submit reflection
- **WHEN** the user submits a reflection
- **THEN** the frontend calls `POST /action/{id}/reflection` with the reflection data and the action session transitions to REFLECTED state

#### Scenario: Skip reflection
- **WHEN** the user dismisses the reflection prompt
- **THEN** the action session remains in ARRIVED state (REFLECTED is optional)

### Requirement: Abandonment detection
The system SHALL detect action abandonment when a user starts a new emotion analysis session without confirming arrival for a previous action session.

#### Scenario: New session abandons previous
- **WHEN** a user with an active action session (NAVIGATING or DEPARTED) starts a new `/sessions/analyze` request
- **THEN** the previous action session is automatically transitioned to ABANDONED state and `trackActionAbandoned` is fired

#### Scenario: Abandonment updates behavior model
- **WHEN** an action session is abandoned
- **THEN** the UserBehaviorState is recomputed with the abandonment signal, reducing `success_signal` and potentially increasing `resistance_level`
