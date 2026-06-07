## ADDED Requirements

### Requirement: Same-session recommendation reaction
The system SHALL allow users to submit a lightweight reaction (positive / neutral / negative) directly on each recommendation card during the same session the recommendation was delivered, via the existing explicit feedback endpoint.

#### Scenario: User reacts positively to a recommendation
- **WHEN** the user taps the positive reaction button on a recommendation card and the frontend calls `POST /sessions/{id}/recommendations/{item_id}/feedback` with `feedback_action: "like"`
- **THEN** a `RecommendationFeedback` row is created with `feedback_type: "explicit"`, `feedback_action: "like"`, `feedback_value: 1.0`, and `metadata_.source: "same_session_reaction"`

#### Scenario: User reacts negatively to a recommendation
- **WHEN** the user taps the negative reaction button on a recommendation card and the frontend calls the endpoint with `feedback_action: "dislike"`
- **THEN** a `RecommendationFeedback` row is created with `feedback_value: 0.0` and `metadata_.source: "same_session_reaction"`

#### Scenario: User skips reaction silently
- **WHEN** the user scrolls past a recommendation card without tapping any reaction button
- **THEN** no explicit feedback is recorded; implicit signals (dwell, scroll depth) continue to be tracked by existing hooks

### Requirement: In-card reaction UI
The frontend SHALL render three reaction buttons (positive / neutral / negative) on each recommendation card in the Result page, positioned below the existing "Go Now" button. Each button SHALL be a single-tap interaction with immediate visual feedback and no confirmation step.

#### Scenario: Reaction button renders on card
- **WHEN** a recommendation card is displayed in the Result page
- **THEN** three reaction buttons are visible: a heart icon (positive), a neutral face icon (neutral), and a dismiss icon (negative)

#### Scenario: Single-tap reaction with visual feedback
- **WHEN** the user taps a reaction button
- **THEN** the tapped button provides immediate visual state change (filled/highlighted) and the API call fires without blocking the UI

#### Scenario: Reaction state is per-card
- **WHEN** the user reacts to recommendation card A with "like" and then scrolls to card B
- **THEN** card A retains its "liked" visual state; card B shows unreacted buttons

### Requirement: Continuation prompt in response
The system SHALL include a `continuation_prompt` field in `AnalyzeResponse` that provides a contextually appropriate prompt for next-session return, based on the user's emotional trajectory during this session.

#### Scenario: Positive trajectory continuation
- **WHEN** the session's emotion analysis shows valence improved from input to output (valence_delta > 0.1)
- **THEN** `continuation_prompt` is set to a warm message acknowledging progress, such as "你今天迈出了一步，明天再来告诉我感觉如何"

#### Scenario: Stable or negative trajectory continuation
- **WHEN** the session's valence_delta is <= 0.1
- **THEN** `continuation_prompt` is set to a supportive presence message, such as "随时回来，我都在这里"

#### Scenario: Cold-start user continuation
- **WHEN** this is the user's first session (session_count <= 1)
- **THEN** `continuation_prompt` is set to "这是你的第一步，随时回来"

#### Scenario: Null continuation for empathy-only path
- **WHEN** the pipeline takes the silent path (empathy_only policy)
- **THEN** `continuation_prompt` is set to "好好休息，需要的时候随时回来"
