## MODIFIED Requirements

### Requirement: Feedback submission endpoint
The system SHALL expose `POST /api/v1/sessions/{session_id}/feedback` to accept user outcome feedback. The system SHALL ALSO accept same-session lightweight reactions via the existing recommendation feedback endpoint `POST /api/v1/sessions/{session_id}/recommendations/{item_id}/feedback` with `source: "same_session_reaction"` in metadata.

#### Scenario: Successful feedback submission
- **WHEN** frontend sends feedback with `went_out: true, satisfaction: 4, mood_after: "better"`
- **THEN** system creates an `InteractionLog` row with `event_type: "feedback_submitted"`, updates the recommendation's outcome fields, and returns `201 Created`

#### Scenario: Feedback without satisfaction
- **WHEN** frontend sends feedback with `went_out: false` and no satisfaction
- **THEN** system records the feedback with `went_out=false`, `satisfaction=null`, and returns `201 Created`

#### Scenario: Same-session reaction triggers feedback tap event
- **WHEN** a same-session reaction is submitted via the recommendation feedback endpoint
- **THEN** the system records a `feedback_tapped` event in `UserBehaviorEvent` with the reaction type, in addition to the `RecommendationFeedback` row
