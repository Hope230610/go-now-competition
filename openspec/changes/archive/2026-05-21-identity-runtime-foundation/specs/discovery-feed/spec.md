## MODIFIED Requirements

### Requirement: Discovery feed endpoint
The system SHALL expose `GET /api/v1/discovery/feed` that returns a hybrid emotional discovery feed. User identity SHALL be resolved from middleware-injected `request.state.user_id`.

#### Scenario: Full feed for user with history
- **WHEN** a user with completed outings requests the discovery feed
- **THEN** the response contains `space_curation`, `ambient_memory`, and `contextual_suggestion`

#### Scenario: Feed for new user without history
- **WHEN** a user with no completed outings requests the discovery feed
- **THEN** the response contains `space_curation`, `ambient_memory: null`, and `contextual_suggestion`

### Requirement: Section 1 — Emotional space curation
The system SHALL generate space curation cards based on the user's current emotion input, using existing space archetype data.

#### Scenario: Space curation from emotion input
- **WHEN** the user's current emotion is "疲劳" with intensity 7
- **THEN** `space_curation` returns 2-3 archetype cards matching low-stimulation, recovery-aligned spaces

#### Scenario: No emotion context available
- **WHEN** no emotion context is available
- **THEN** `space_curation` returns a default set of universally low-pressure spaces

### Requirement: Section 2 — Ambient memory
The system SHALL surface relevant user memory as ambient context when the user has completed outings.

#### Scenario: Memory with positive outcome
- **WHEN** the user's most recent outing had `satisfaction >= 4`
- **THEN** `ambient_memory` returns a positive narrative

#### Scenario: No memory available
- **WHEN** the user has no completed outings
- **THEN** `ambient_memory` is `null`

### Requirement: Section 3 — Contextual suggestions
The system SHALL generate lightweight contextual suggestions based on time of day and behavior state.

#### Scenario: Evening suggestion
- **WHEN** the current time is between 20:00-23:00 and behavior state is "resistant"
- **THEN** `contextual_suggestion` returns a gentle evening suggestion

#### Scenario: No behavior state available
- **WHEN** no `UserBehaviorState` exists for the user
- **THEN** `contextual_suggestion` uses time-of-day only

### Requirement: Discovery feed language constraints
All text in the discovery feed SHALL follow Go Now's behavioral philosophy.

#### Scenario: No pressure language
- **WHEN** any discovery feed text is generated
- **THEN** the text SHALL NOT contain words implying obligation, failure, or productivity framing

#### Scenario: No momentum exposure
- **WHEN** the discovery feed is generated
- **THEN** the feed SHALL NOT expose raw behavioral metrics
