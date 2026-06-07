## ADDED Requirements

### Requirement: Encouragement generation service
The system SHALL implement an `EncouragementService` that generates personalized encouragement messages based on user behavior data and emotional trends. The service SHALL reuse the `motivation_message.txt` prompt template with enriched context.

#### Scenario: Generate encouragement for active user
- **WHEN** `EncouragementService.generate(user_id)` is called for a user with >= 5 sessions
- **THEN** the service injects `recovery_velocity`, `recent_emotions`, `trajectory`, and `highlight` into the motivation prompt and returns a 15-30 character warm Chinese message

#### Scenario: Encouragement caching
- **WHEN** an encouragement message was generated within the last 24 hours
- **THEN** the cached message is returned without an LLM call

#### Scenario: Cache invalidation on state change
- **WHEN** a user completes a new session (emotion analysis + feedback)
- **THEN** the cached encouragement is invalidated and regenerated on next request

### Requirement: Encouragement language constraints
All generated encouragement messages SHALL follow Go Now's companion tone: gentle, non-judgmental, non-productivity-framing, 15-30 Chinese characters.

#### Scenario: No gamification language
- **WHEN** an encouragement message is generated
- **THEN** it SHALL NOT contain streak-counting language ("连续X天"), achievement badges, competitive framing, or guilt-inducing phrases

#### Scenario: Warm companion tone
- **WHEN** an encouragement message is generated
- **THEN** it SHALL read as something a gentle friend would say, not a coach or therapist

#### Scenario: Crisis-safe output
- **WHEN** the user's recent emotion data includes high-intensity negative emotions
- **THEN** the encouragement SHALL be purely supportive without pushing action, e.g., "我在呢" rather than suggesting going out

### Requirement: Encouragement API endpoint
The system SHALL expose `GET /api/v1/user/encouragement` that returns the current encouragement message. The response SHALL include `message` (text) and `context_type` (improving/steady/gentle_push/recovery_support).

#### Scenario: Successful encouragement fetch
- **WHEN** the frontend requests encouragement
- **THEN** the response contains a `message` string and a `context_type` indicating the encouragement category

#### Scenario: Encouragement for cold-start user
- **WHEN** the user has < 3 sessions
- **THEN** the message is a generic warm welcome: "欢迎来到现在就出发，想出门的时候随时找我"
