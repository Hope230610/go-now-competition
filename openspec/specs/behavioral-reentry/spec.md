## ADDED Requirements

### Requirement: Re-entry detection on app resume
The system SHALL detect unresolved action sessions when the user opens the app. The re-entry engine SHALL query for active ActionSessions (state in NAVIGATING, DEPARTED, or ARRIVED) belonging to the user and return them ordered by resume priority.

#### Scenario: User returns with unresolved session
- **WHEN** the user opens the app and has an ActionSession in NAVIGATING state for more than 10 minutes
- **THEN** the system SHALL return the session as a re-entry candidate with priority P1 (departure unconfirmed)

#### Scenario: User returns with arrived but unreflected session
- **WHEN** the user opens the app and has an ActionSession in ARRIVED state without a reflection
- **THEN** the system SHALL return the session as a re-entry candidate with priority P0 (reflection pending)

#### Scenario: User returns with no unresolved sessions
- **WHEN** the user opens the app and has no active ActionSessions
- **THEN** the re-entry response SHALL be empty and the app proceeds with normal flow

### Requirement: Re-entry priority ordering
The system SHALL assign re-entry priority using the following hierarchy: P0 = reflection pending (ARRIVED, no reflection), P1 = departure unconfirmed (NAVIGATING, >10min), P2 = abandonment risk (any active state, >2h since last activity). When multiple sessions exist, they SHALL be returned in priority order.

#### Scenario: P0 session takes precedence
- **WHEN** the user has both an ARRIVED/unreflected session and a NAVIGATING session >10min old
- **THEN** the ARRIVED session SHALL be returned first

#### Scenario: P2 session with pending intervention
- **WHEN** the user has a NAVIGATING session >2h old with a pending departure_hesitation intervention
- **THEN** the session SHALL be returned with priority P2 and the pending intervention attached

### Requirement: Re-entry API endpoint
The system SHALL expose `GET /api/v1/action/reentry/{user_id}` returning a list of unresolved sessions with their current state, pending interventions, place context, and resume priority. The response SHALL NOT include sessions older than 24 hours or in terminal states (ABANDONED, REFLECTED).

#### Scenario: Active session returned
- **WHEN** a GET request is made to the re-entry endpoint for a user with an active ActionSession
- **THEN** the response includes session_id, action_state, place_name, resume_priority, pending_intervention (nullable), and time since last activity

#### Scenario: Stale sessions excluded
- **WHEN** the user has an ActionSession older than 24 hours
- **THEN** that session SHALL NOT appear in the re-entry response

### Requirement: Re-entry prompt suppression after dismissal
The system SHALL track re-entry prompt dismissal count per ActionSession. After 3 consecutive dismissals of re-entry prompts for the same session, the session SHALL be excluded from future re-entry responses unless the user explicitly initiates a new session for the same place.

#### Scenario: Dismissal count increments
- **WHEN** the user dismisses a re-entry prompt for session X
- **THEN** the dismissal count for session X increments by 1

#### Scenario: Suppression after 3 dismissals
- **WHEN** session X has been dismissed 3 times via re-entry prompts
- **THEN** session X SHALL NOT appear in subsequent re-entry responses

### Requirement: Re-entry integrates with intervention scheduler
The re-entry engine SHALL read pending_intervention fields that were set by the deferred intervention scheduler. When returning unresolved sessions, the re-entry response SHALL include the pending intervention's type, copy text, and pressure level.

#### Scenario: Scheduler-set intervention delivered on resume
- **WHEN** the background scheduler set pending_intervention = "departure_hesitation" for session X
- **AND** the user opens the app
- **THEN** the re-entry response for session X includes the departure_hesitation intervention with its copy text
