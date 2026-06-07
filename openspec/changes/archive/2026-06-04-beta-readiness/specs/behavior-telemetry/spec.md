## ADDED Requirements

### Requirement: Discovery telemetry events
The frontend SHALL emit telemetry events for all discovery page interactions. All events SHALL include `user_id`, `timestamp`, `emotion` (current or null), `session_id`, and `location` (if available).

#### Scenario: discover_open event
- **WHEN** the Discover page mounts
- **THEN** a `discover_open` event is emitted

#### Scenario: discover_card_click event
- **WHEN** the user taps an EmotionFeedCard
- **THEN** a `discover_card_click` event is emitted with `place_id` in event_data

#### Scenario: discover_navigation_start event
- **WHEN** the user taps the navigation CTA on an EmotionFeedCard
- **THEN** a `discover_navigation_start` event is emitted with `place_id` in event_data

### Requirement: Go Now telemetry events
The frontend SHALL emit telemetry events for the core emotion analysis flow.

#### Scenario: emotion_submit event
- **WHEN** the user taps the "帮我做决定" CTA on the Home page
- **THEN** an `emotion_submit` event is emitted with `input_length` in event_data

#### Scenario: analysis_complete event
- **WHEN** the analysis pipeline completes and the Result page loads
- **THEN** an `analysis_complete` event is emitted with `recommendation_count` in event_data

#### Scenario: recommendation_view event
- **WHEN** the Result page renders recommendations
- **THEN** a `recommendation_view` event is emitted after 2 seconds (existing `recommendation_delivered` counts as this)

#### Scenario: recommendation_expand event
- **WHEN** the user expands the "为什么推荐这里" reasoning section
- **THEN** a `recommendation_expand` event is emitted

#### Scenario: recommendation_navigation event
- **WHEN** the user taps the "出发" CTA on the Result page
- **THEN** a `recommendation_navigation` event is emitted (existing `navigation_opened` counts as this)

### Requirement: Action telemetry events
The frontend SHALL emit telemetry events for the full action lifecycle. Events for `navigation_started`, `departure_confirmed`, `arrival_confirmed` already exist in eventService.ts and SHALL be verified as firing correctly.

#### Scenario: action_abandoned event
- **WHEN** a user starts a new emotion analysis while having an active ActionSession
- **THEN** an `action_abandoned` event is emitted (already implemented in Home.tsx)

### Requirement: Reflection telemetry events
The frontend SHALL emit telemetry events for the reflection flow on the Result page.

#### Scenario: reflection_open event
- **WHEN** the reflection prompt appears after arrival confirmation
- **THEN** a `reflection_open` event is emitted

#### Scenario: reflection_submit event
- **WHEN** the user submits a reflection
- **THEN** a `reflection_submit` event is emitted with `emotion_selected` in event_data

#### Scenario: reflection_skip event
- **WHEN** the user taps "跳过" on the reflection prompt
- **THEN** a `reflection_skip` event is emitted

### Requirement: Profile telemetry events
The frontend SHALL emit telemetry events for profile page interactions.

#### Scenario: profile_open event
- **WHEN** the Profile page mounts
- **THEN** a `profile_open` event is emitted

#### Scenario: encouragement_view event
- **WHEN** the encouragement card is visible on the Profile page
- **THEN** an `encouragement_view` event is emitted after 1 second

### Requirement: Event payload standardization
All telemetry events SHALL use a consistent payload structure with required fields.

#### Scenario: Standard event payload
- **WHEN** any telemetry event is emitted
- **THEN** the event payload includes `event_type` (string), `session_id` (string or null), and `event_data` (object with optional fields: `emotion`, `place_id`, `input_length`, `recommendation_count`, `emotion_selected`)
