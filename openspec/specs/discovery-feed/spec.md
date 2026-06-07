## MODIFIED Requirements

### Requirement: Discovery feed endpoint
The system SHALL expose `GET /api/v1/discovery/feed` that returns a hybrid emotional discovery feed with three sections. User identity SHALL be resolved from middleware-injected `request.state.user_id`. The response schema SHALL include `emotion_space_dimensions` containing the user's current need vector, atmosphere preference, and graph traversal depth for debugging.

#### Scenario: Full feed for user with history
- **WHEN** a user with completed outings requests the discovery feed
- **THEN** the response contains `space_curation` (Section 1), `ambient_memory` (Section 2), `contextual_suggestion` (Section 3), and `emotion_space_dimensions` (debug info)

#### Scenario: Feed for new user without history
- **WHEN** a user with no completed outings requests the discovery feed
- **THEN** the response contains `space_curation` (Section 1), `ambient_memory: null` (Section 2), `contextual_suggestion` (Section 3), and `emotion_space_dimensions` with default values

### Requirement: Section 1 — Emotional space curation
The system SHALL generate space curation cards using the unified Emotion Space Map graph traversal: (1) resolve user's current emotion to needs via emotion_need_edges, (2) resolve needs to scenes via need_scene_edges, (3) match real places to each scene via the unified `EmotionSpaceScorer`, (4) bind cards to real `place_id` and `coordinates` when available. This section SHALL be rule-based with no LLM calls. Each card SHALL include `scene_id`, `atmosphere_id`, `emotion_rationale` (rendered template string from graph edge), `need_type`, and optionally `place_id` and `coordinates`.

#### Scenario: Space curation from emotion input with real places
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7 and user location is available
- **THEN** `space_curation` returns 2-3 cards where each card has `place_id`, `coordinates`, `scene_id`, `atmosphere_id`, `need_type`, `emotion_rationale`, `match_score`, and `title` referencing real nearby places matched through the graph

#### Scenario: Space curation without user location
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7 but no user location is available
- **THEN** `space_curation` returns 2-3 scene archetype cards with `scene_id`, `atmosphere_id`, `need_type`, and `emotion_rationale` but without `place_id` or `coordinates`

#### Scenario: Space curation uses unified scoring
- **WHEN** space curation cards are generated
- **THEN** each card's `match_score` is computed by the `EmotionSpaceScorer` with full score_breakdown available in the API response

#### Scenario: No emotion context available
- **WHEN** no emotion context is available (no current or recent emotion data)
- **THEN** `space_curation` returns a default set of 2-3 cards for universally low-pressure scenes (quiet_recovery, gentle_walk) with coordinates when location is available

#### Scenario: Low-confidence scene resolution
- **WHEN** the top scene candidate has confidence below 0.3
- **THEN** `space_curation` uses the default scene "quiet_recovery" and logs the low-confidence case

## ADDED Requirements (untouched)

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
The system SHALL generate lightweight contextual suggestions based on time of day, behavior state, AND user proximity to relevant places. When user location is available, suggestions SHALL reference specific nearby places instead of generic advice.

#### Scenario: Evening suggestion with nearby place
- **WHEN** the current time is between 20:00-23:00, behavior state is "resistant", and user is within 1km of a quiet cafe
- **THEN** `contextual_suggestion` returns a place-specific suggestion like "附近有一家安静的咖啡馆，适合现在去坐坐" with `place_id` and `coordinates`

#### Scenario: Evening suggestion without location
- **WHEN** the current time is between 20:00-23:00 and behavior state is "resistant" but no user location is available
- **THEN** `contextual_suggestion` returns a generic suggestion like "夜晚适合找一个安静的地方坐一会儿" (backward compatible)

#### Scenario: Afternoon suggestion
- **WHEN** the current time is between 14:00-17:00 and behavior state is "activated"
- **THEN** `contextual_suggestion` returns a slightly more active suggestion, referencing a nearby park or walking route if location is available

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

## ADDED Requirements

### Requirement: Discovery feed emotion space dimensions
The `DiscoveryFeedResponse` schema SHALL include an `emotion_space_dimensions` field containing: `need_vector` (object with recovery/exploration/connection/release scores from current EmotionAnalysis), `atmosphere_preference` (the user's desired atmosphere group derived from valence/arousal), `graph_traversal_summary` (object with {needs_resolved: int, scenes_matched: int, places_scored: int, top_path: string}).

#### Scenario: Emotion space dimensions for active user
- **WHEN** a user with a current emotion state requests the discovery feed
- **THEN** emotion_space_dimensions.need_vector reflects the current emotion-to-need mapping (e.g., {"recovery": 0.9, "exploration": 0.1, "connection": 0.3, "release": 0.2})

#### Scenario: Emotion space dimensions for cold-start user
- **WHEN** a user without prior emotion data requests the discovery feed
- **THEN** emotion_space_dimensions uses balanced defaults (all needs at 0.25) and atmosphere_preference is null
