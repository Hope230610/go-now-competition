## ADDED Requirements

### Requirement: Discovery feed endpoint
The system SHALL expose `GET /api/v1/discovery/feed` that returns a hybrid emotional discovery feed with three sections.

#### Scenario: Full feed for user with history
- **WHEN** a user with completed outings requests the discovery feed
- **THEN** the response contains `space_curation` (Section 1), `ambient_memory` (Section 2), and `contextual_suggestion` (Section 3)

#### Scenario: Feed for new user without history
- **WHEN** a user with no completed outings requests the discovery feed
- **THEN** the response contains `space_curation` (Section 1), `ambient_memory: null` (Section 2), and `contextual_suggestion` (Section 3)

### Requirement: Section 1 — Emotional space curation
The system SHALL generate space curation cards based on the user's current emotion input or last known emotion, using existing space archetype data from the spec registry. This section SHALL be rule-based with no LLM calls.

#### Scenario: Space curation from emotion input
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7
- **THEN** `space_curation` returns 2-3 space archetype cards matching low-stimulation, recovery-aligned archetypes (e.g., "安静的咖啡馆", "公园长椅", "书店角落")

#### Scenario: Space curation uses archetype data
- **WHEN** space curation cards are generated
- **THEN** each card contains `space_type`, `title`, `emotion_match_reason`, and `tags` derived from the archetype's `stimulation_level`, `social_pressure`, and `recovery_alignment` attributes

#### Scenario: No emotion context available
- **WHEN** no emotion context is available (no current or recent emotion data)
- **THEN** `space_curation` returns a default set of 2-3 universally low-pressure spaces

### Requirement: Section 2 — Ambient memory
The system SHALL surface relevant user memory as ambient context when the user has completed outings.

#### Scenario: Memory with positive outcome
- **WHEN** the user's most recent outing had `satisfaction >= 4` and `mood_after: "better"`
- **THEN** `ambient_memory` returns a narrative like "你上次在类似空间恢复得还不错" with the location name if available

#### Scenario: Memory with neutral outcome
- **WHEN** the user's most recent outing had `satisfaction: 3`
- **THEN** `ambient_memory` returns a neutral observation without judgment

#### Scenario: No memory available
- **WHEN** the user has no completed outings
- **THEN** `ambient_memory` is `null`

### Requirement: Section 3 — Contextual suggestions
The system SHALL generate lightweight contextual suggestions based on time of day and behavior state.

#### Scenario: Evening suggestion
- **WHEN** the current time is between 20:00-23:00 and behavior state is "resistant"
- **THEN** `contextual_suggestion` returns a gentle suggestion like "夜晚适合找一个安静的地方坐一会儿"

#### Scenario: Afternoon suggestion
- **WHEN** the current time is between 14:00-17:00 and behavior state is "activated"
- **THEN** `contextual_suggestion` returns a slightly more active suggestion like "下午光线正好，适合去走走"

#### Scenario: No behavior state available
- **WHEN** no `UserBehaviorState` exists for the user
- **THEN** `contextual_suggestion` uses time-of-day only, ignoring behavior state

### Requirement: Discovery feed language constraints
All text in the discovery feed SHALL follow Go Now's behavioral philosophy: gentle, non-judgmental, non-productivity-framing.

#### Scenario: No pressure language
- **WHEN** any discovery feed text is generated
- **THEN** the text SHALL NOT contain words implying obligation ("应该", "需要", "必须"), failure ("失败", "放弃"), or productivity framing ("坚持", "打卡", "连续")

#### Scenario: No momentum exposure
- **WHEN** the discovery feed is generated
- **THEN** the feed SHALL NOT expose raw behavioral metrics (momentum, resistance_level, activation_capacity) to the user
