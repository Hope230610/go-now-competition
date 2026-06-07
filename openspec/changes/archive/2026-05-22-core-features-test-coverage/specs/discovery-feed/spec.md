## MODIFIED Requirements

### Requirement: Section 1 — Emotional space curation
The system SHALL generate space curation cards based on the user's current emotion input or last known emotion, using existing space archetype data from the spec registry. This section SHALL be rule-based with no LLM calls. Cards SHALL include `place_id` and `coordinates` (lat, lng) when real places are matched to the archetype, enabling map visualization. Cards SHALL also include a `collected` boolean reflecting whether the user has bookmarked this place.

#### Scenario: Space curation from emotion input with real places
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7 and user location is available
- **THEN** `space_curation` returns 2-3 space archetype cards where each card has `place_id`, `coordinates`, `collected`, and `title` referencing real nearby places matching the archetype

#### Scenario: Space curation without user location
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7 but no user location is available
- **THEN** `space_curation` returns 2-3 space archetype cards without `place_id` or `coordinates` (backward compatible), and `collected` is `false`

#### Scenario: Space curation uses archetype data
- **WHEN** space curation cards are generated
- **THEN** each card contains `space_type`, `title`, `emotion_match_reason`, `tags`, `collected`, and optionally `place_id` and `coordinates` derived from the archetype's matching real places

#### Scenario: No emotion context available
- **WHEN** no emotion context is available (no current or recent emotion data)
- **THEN** `space_curation` returns a default set of 2-3 universally low-pressure spaces with coordinates when location is available, and `collected` reflecting user collection state

#### Scenario: Collection state populated from user collections
- **WHEN** space curation cards are generated for a user who has collected one of the matched places
- **THEN** that card's `collected` field is `true` while others are `false`
