## ADDED Requirements

### Requirement: Route-level feedback collection
The system SHALL accept route-level feedback via `POST /api/v1/routes/{route_id}/feedback` with feedback_type (explicit/implicit), feedback_action (like/dislike/skip/completed/abandoned), and optional metadata.

#### Scenario: Route completion feedback
- **WHEN** a user completes all stops on a route and submits feedback with action="completed"
- **THEN** the system SHALL create feedback records for the route and all its stops with positive values

#### Scenario: Route abandonment feedback
- **WHEN** a user abandons a route after 2 of 4 stops and submits feedback with action="abandoned"
- **THEN** the system SHALL create feedback records for visited stops (positive) and unvisited stops (neutral)

#### Scenario: Route like feedback
- **WHEN** a user taps "like" on a route card
- **THEN** the system SHALL create a route-level feedback with feedback_action="like", feedback_value=1.0

### Requirement: Route feedback aggregation
The system SHALL aggregate route-level feedback to compute route success metrics: completion_rate, avg_stops_visited, route_sentiment.

#### Scenario: Route completion rate computation
- **WHEN** a route template (same stop sequence) has been used 20 times with 15 completions
- **THEN** the completion_rate SHALL be 0.75

#### Scenario: Route sentiment aggregation
- **WHEN** a route has 10 feedbacks: 7 likes, 2 dislikes, 1 skip
- **THEN** the route_sentiment SHALL be 0.6 (7×1.0 + 2×0.0 + 1×0.2) / 10

### Requirement: Route feedback API endpoint
The system SHALL expose `POST /api/v1/routes/{route_id}/feedback` and `GET /api/v1/routes/{route_id}/feedback/stats`.

#### Scenario: Submit route feedback
- **WHEN** a valid route feedback request is submitted
- **THEN** the system SHALL return 201 Created

#### Scenario: Get route feedback stats
- **WHEN** GET /api/v1/routes/{route_id}/feedback/stats is called
- **THEN** the response SHALL contain completion_rate, avg_stops_visited, route_sentiment, total_feedbacks
