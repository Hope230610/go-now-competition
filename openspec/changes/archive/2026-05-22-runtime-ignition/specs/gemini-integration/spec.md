## ADDED Requirements

### Requirement: AI provider returns real output
The system SHALL call the configured AI provider (Volcengine or Gemini) and return real analysis, not fallback content.

#### Scenario: Emotion analysis is non-empty
- **WHEN** the pipeline processes input text through the emotion analysis step
- **THEN** the emotion label is a recognized value from the emotion taxonomy
- **THEN** the confidence score is a number between 0 and 1

#### Scenario: Recommendation contains structured items
- **WHEN** the pipeline generates recommendations
- **THEN** each recommendation item contains `title`, `description`, and `reason` fields
- **THEN** at least 1 recommendation item is returned

#### Scenario: Motivation message is non-empty
- **WHEN** the pipeline generates a motivation message
- **THEN** the message is a non-empty string
- **THEN** the message does not contain fallback markers (e.g., "I'm sorry, I couldn't")

### Requirement: Decision integrity is tracked
The system SHALL include decision_integrity metadata in the API response.

#### Scenario: Decision integrity present
- **WHEN** the analysis endpoint returns a successful response
- **THEN** the response contains a `decision_integrity` object
- **THEN** `decision_integrity.status` is not `"full_degraded"` under normal AI conditions

#### Scenario: Fallback count matches logs
- **WHEN** the pipeline completes
- **THEN** `decision_integrity.fallback_count` matches the actual number of fallback activations in the response
