## MODIFIED Requirements

### Requirement: User memory summary endpoint
The system SHALL expose `GET /api/v1/user/memory/summary` that returns an aggregated memory summary for the user. User identity SHALL be resolved from middleware-injected `request.state.user_id`.

#### Scenario: User with outing history
- **WHEN** a user has 3 completed outings with `went_outcome=true` and `feedback_status=COMPLETED`
- **THEN** the response includes `last_outing`, `days_since_outing`, `total_outings`, `streak`, and `trajectory_hint`

#### Scenario: Trajectory hint from momentum
- **WHEN** the user's `UserBehaviorState.momentum` is `0.5`
- **THEN** `trajectory_hint` is `"improving"`

#### Scenario: Trajectory hint stable range
- **WHEN** the user's `UserBehaviorState.momentum` is `0.1`
- **THEN** `trajectory_hint` is `"stable"`

#### Scenario: Trajectory hint struggling range
- **WHEN** the user's `UserBehaviorState.momentum` is `-0.4`
- **THEN** `trajectory_hint` is `"struggling"`

#### Scenario: No outing history
- **WHEN** a user has no completed outings
- **THEN** the response includes `last_outing: null`, `total_outings: 0`, `trajectory_hint` derived from default momentum

#### Scenario: Raw momentum never exposed
- **WHEN** the memory summary is computed
- **THEN** the response SHALL NOT contain the raw `momentum` value

### Requirement: User memory timeline endpoint
The system SHALL expose `GET /api/v1/user/memory/timeline` that returns the user's outing history. User identity SHALL be resolved from middleware-injected `request.state.user_id`.

#### Scenario: Timeline with outing history
- **WHEN** a user has 5 completed outings
- **THEN** the response returns up to 20 entries sorted by `feedback_at` DESC

#### Scenario: Only completed outings included
- **WHEN** a user has recommendations with `went_outcome=false` or `feedback_status=PENDING`
- **THEN** those recommendations are excluded from the timeline

#### Scenario: Empty timeline
- **WHEN** a user has no completed outings
- **THEN** the response returns `{"entries": []}`

#### Scenario: Pagination
- **WHEN** a user requests `?page=2&limit=10`
- **THEN** the response returns correct pagination metadata
