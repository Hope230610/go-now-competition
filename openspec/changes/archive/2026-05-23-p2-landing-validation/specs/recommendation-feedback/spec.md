## MODIFIED Requirements

### Requirement: Recommendation feedback API endpoints
The system SHALL expose:
- `POST /api/v1/sessions/{session_id}/recommendations/{item_id}/feedback` for explicit feedback
- `POST /api/v1/sessions/{session_id}/recommendations/{item_id}/implicit` for implicit feedback
- `GET /api/v1/users/{user_id}/feedback/stats` for aggregated feedback statistics

#### Scenario: Explicit feedback endpoint returns 201
- **WHEN** a valid explicit feedback request is submitted
- **THEN** the system returns `201 Created` with the feedback ID

#### Scenario: Implicit feedback endpoint returns 202
- **WHEN** a valid implicit feedback request is submitted
- **THEN** the system returns `202 Accepted`

#### Scenario: Feedback stats endpoint returns aggregated data
- **WHEN** `GET /api/v1/users/{user_id}/feedback/stats` is called
- **THEN** the system returns `total_feedbacks`, `success_rate`, and `place_type_success` breakdown

#### Scenario: Invalid recommendation_item_id
- **WHEN** feedback references a `recommendation_item_id` that does not exist
- **THEN** the system returns `404 Not Found`

#### Scenario: Duplicate explicit feedback within 24h flagged
- **WHEN** a user submits "like" feedback for the same item_id within 24 hours of a previous "like"
- **THEN** the feedback is persisted with `metadata_.is_duplicate: true` and returns `201 Created`

#### Scenario: Short dwell event discarded
- **WHEN** an implicit feedback request has `dwell_seconds: 2` (below 3-second threshold)
- **THEN** the system returns `422 Unprocessable Entity` and does not persist the event
