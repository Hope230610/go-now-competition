## ADDED Requirements

### Requirement: Action session creation on CTA activation
The system SHALL create an `ActionSession` when the user activates the primary action CTA ("出发 →") on the Result page. The ActionSession SHALL be linked to the originating `EmotionSession` and SHALL capture the destination place information. The ActionSession SHALL include reconnect metadata for cross-session behavior persistence.

#### Scenario: CTA tap creates action session
- **WHEN** the user taps the primary action CTA on the Result page with a valid session_id and selected recommendation
- **THEN** the frontend sends `POST /api/v1/sessions/{session_id}/action` with place context, the backend creates an `ActionSession` with `action_state: NAVIGATING`, and returns the action_session_id

#### Scenario: CTA tap without recommendation
- **WHEN** the user taps the primary action CTA but no recommendation has been selected
- **THEN** the system returns `400 Bad Request` and no ActionSession is created

#### Scenario: Duplicate CTA tap is idempotent
- **WHEN** the user taps the primary action CTA multiple times rapidly
- **THEN** only one ActionSession SHALL be created; subsequent taps return the existing action_session_id

#### Scenario: Reconnect metadata initialized
- **WHEN** a new ActionSession is created
- **THEN** `reconnect_required` SHALL be true, `last_active_at` SHALL be set to current timestamp, `pending_intervention` SHALL be null, and `resume_priority` SHALL be null

### Requirement: External map navigation via deeplink
The frontend SHALL open the user's native map application via platform deeplink (`applemaps://` on iOS, `comgooglemaps://` or `https://maps.google.com` web fallback on Android/desktop) with the destination coordinates or place name.

#### Scenario: iOS user opens navigation
- **WHEN** the user taps the primary action CTA on an iOS device
- **THEN** the system opens Apple Maps with the destination pre-filled for navigation

#### Scenario: Android user opens navigation
- **WHEN** the user taps the primary action CTA on an Android device
- **THEN** the system attempts Google Maps deeplink; if unavailable, falls back to Google Maps web URL

#### Scenario: Desktop user opens navigation
- **WHEN** the user taps the primary action CTA on a desktop browser
- **THEN** the system opens Google Maps web in a new tab with the destination

### Requirement: Action state lifecycle
The system SHALL maintain an action state machine with states: `NAVIGATING` → `DEPARTED` → `ARRIVED` / `ABANDONED` → `REFLECTED`. Each transition SHALL be triggered by explicit user action or timeout. State transitions SHALL update `last_active_at` on the ActionSession.

#### Scenario: Navigation opened sets state
- **WHEN** the ActionSession is created and map navigation is opened
- **THEN** `action_state` is `NAVIGATING` and `navigation_opened_at` is set

#### Scenario: User confirms departure
- **WHEN** the user taps "已经出发了" confirmation
- **THEN** `action_state` transitions to `DEPARTED` and `departure_confirmed_at` is set and `last_active_at` is updated

#### Scenario: User confirms arrival
- **WHEN** the user taps arrival confirmation (or submits reflection)
- **THEN** `action_state` transitions to `ARRIVED` and `arrival_confirmed_at` is set and `last_active_at` is updated

#### Scenario: Action abandoned by timeout
- **WHEN** 4 hours pass since `navigation_opened_at` without departure confirmation
- **THEN** `action_state` transitions to `ABANDONED` and `abandoned_at` is set automatically

#### Scenario: User reflects after action
- **WHEN** the user submits a reflection after arrival
- **THEN** `action_state` transitions to `REFLECTED` and `reflected_at` is set and `last_active_at` is updated

### Requirement: Soft post-navigation confirmation UI
After map navigation is opened, the frontend SHALL present a low-pressure confirmation prompt ("已经出发了吗？") that allows the user to confirm departure without re-entering the app flow.

#### Scenario: Confirmation prompt appears after navigation
- **WHEN** the user returns to the Go Now app after opening map navigation
- **THEN** a non-blocking prompt appears with "已经出发了吗？" and a soft confirmation action

#### Scenario: Confirmation prompt is dismissible
- **WHEN** the user dismisses the departure confirmation prompt
- **THEN** the prompt is dismissed without penalty; the action_state remains NAVIGATING

### Requirement: Optional arrival reflection
The system SHALL provide an optional reflection entry point after arrival confirmation, allowing the user to share how they feel about the action. Reflection SHALL be entirely optional. The reflection UI SHALL support both inline reflection (on arrival) and deferred reflection (via re-entry prompt).

#### Scenario: Reflection entry appears after arrival
- **WHEN** the user confirms arrival or returns to the app after estimated travel time
- **THEN** a gentle prompt appears: "到了吗？想说说感受吗？" with emotional self-report options and skip option

#### Scenario: Reflection is skipped
- **WHEN** the user dismisses or ignores the reflection prompt
- **THEN** no further prompts appear for this action session; `action_state` remains `ARRIVED`

#### Scenario: Reflection submitted
- **WHEN** the user submits reflection text or emotional self-report
- **THEN** the reflection is stored in `ActionSession.metadata_` and `action_state` transitions to `REFLECTED`

#### Scenario: Deferred reflection via re-entry
- **WHEN** the user opens the app with an ARRIVED/unreflected session
- **THEN** the re-entry engine presents a reflection prompt with emotional self-report options

### Requirement: Action session auto-abandonment
The system SHALL automatically transition an ActionSession to `ABANDONED` if no state change occurs within 4 hours of `navigation_opened_at`. This SHALL NOT trigger any user-facing notification.

#### Scenario: Timeout triggers abandonment
- **WHEN** 4 hours elapse since `navigation_opened_at` without departure confirmation
- **THEN** `action_state` becomes `ABANDONED` and `abandoned_at` is set to current timestamp

#### Scenario: Abandonment is silent
- **WHEN** an ActionSession auto-abandons
- **THEN** no push notification, in-app message, or email is sent to the user
