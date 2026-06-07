## MODIFIED Requirements

### Requirement: Section 1 — Emotional space curation
The system SHALL generate space curation cards based on the user's current emotion input or last known emotion, using existing space archetype data from the spec registry. This section SHALL be rule-based with no LLM calls. Cards SHALL now include `place_id` and `coordinates` (lat, lng) when real places are matched to the archetype, enabling map visualization.

#### Scenario: Space curation from emotion input with real places
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7 and user location is available
- **THEN** `space_curation` returns 2-3 space archetype cards where each card has `place_id`, `coordinates`, and `title` referencing real nearby places matching the archetype (e.g., actual cafe names near the user)

#### Scenario: Space curation without user location
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7 but no user location is available
- **THEN** `space_curation` returns 2-3 space archetype cards without `place_id` or `coordinates` (backward compatible)

#### Scenario: Space curation uses archetype data
- **WHEN** space curation cards are generated
- **THEN** each card contains `space_type`, `title`, `emotion_match_reason`, `tags`, and optionally `place_id` and `coordinates` derived from the archetype's matching real places

#### Scenario: No emotion context available
- **WHEN** no emotion context is available (no current or recent emotion data)
- **THEN** `space_curation` returns a default set of 2-3 universally low-pressure spaces with coordinates when location is available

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
