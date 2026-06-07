## ADDED Requirements

### Requirement: Session analysis endpoint responds
The system SHALL process emotion analysis requests via `POST /api/v1/sessions/analyze`.

#### Scenario: Valid request produces JSON response
- **WHEN** a POST request is sent to `/api/v1/sessions/analyze` with body `{"text": "今天心情很低落，不想说话"}`
- **THEN** the response is HTTP 200
- **THEN** the response body is valid JSON

#### Scenario: Response contains required fields
- **WHEN** the analysis endpoint returns successfully
- **THEN** the response contains all of: `emotion_analysis`, `scenario_reasoning`, `recommendations`, `motivation_message`

#### Scenario: Invalid request returns error
- **WHEN** a POST request is sent to `/api/v1/sessions/analyze` with empty body `{}`
- **THEN** the response is HTTP 4xx with an error message

### Requirement: Session state is persisted
The system SHALL create database records for each pipeline step.

#### Scenario: Database records created
- **WHEN** a successful analysis completes
- **THEN** records exist in: emotion_sessions, emotion_snapshots, emotion_analyses, scenarios, recommendations, recommendation_items, motivation_messages
