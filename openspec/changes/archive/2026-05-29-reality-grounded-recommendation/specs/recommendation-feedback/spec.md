## MODIFIED Requirements

### Requirement: Feedback collection API
The system SHALL expose `POST /api/v1/recommendations/{id}/feedback` accepting `FeedbackCreate` schema. Valid `feedback_type` values SHALL include: `positive`, `negative`, `not_helpful`, `place_confirmed`, `place_wrong`, `place_visited`. The `place_confirmed` and `place_wrong` types are new signals for reality-grounded recommendation quality.

#### Scenario: User confirms place is real and relevant
- **WHEN** user submits feedback with `feedback_type: "place_confirmed"` for recommendation "天目里"
- **THEN** the system records the feedback and increases the PlaceEmotion weight for (天目里, photo_intent) by +0.05

#### Scenario: User reports wrong place
- **WHEN** user submits feedback with `feedback_type: "place_wrong"` for recommendation "天目里"
- **THEN** the system records the feedback and decreases the PlaceEmotion weight for (天目里, photo_intent) by -0.1

#### Scenario: User reports visiting the recommended place
- **WHEN** user submits feedback with `feedback_type: "place_visited"`
- **THEN** the system records the visit and increases the PlaceEmotion weight by +0.1 (stronger signal than confirmation)

### Requirement: Feedback aggregation
The system SHALL aggregate feedback signals per place and per archetype. Weekly aggregation SHALL compute: `confirmation_rate = place_confirmed / (place_confirmed + place_wrong)`, `visit_rate = place_visited / total_recommendations`. These rates SHALL influence POI retrieval ranking.

#### Scenario: High confirmation rate boosts place ranking
- **WHEN** a place has `confirmation_rate: 0.9` over 20 feedback entries
- **THEN** the place receives a +0.15 ranking boost in `POIRetrievalService`

#### Scenario: Low confirmation rate penalizes place
- **WHEN** a place has `confirmation_rate: 0.2` over 10 feedback entries
- **THEN** the place receives a -0.2 ranking penalty in `POIRetrievalService`

### Requirement: Feedback schema extension
The `FeedbackCreate` schema SHALL include an optional `correct_place_name` field (string, nullable) that users can provide when `feedback_type` is `"place_wrong"`. This field captures the user's correction for intent-aware learning.

#### Scenario: User provides correct place name
- **WHEN** user submits `feedback_type: "place_wrong"` with `correct_place_name: "曲院风荷"`
- **THEN** the system records the correction and creates a learning signal that maps the original intent+emotion to "曲院风荷" for future recommendations
