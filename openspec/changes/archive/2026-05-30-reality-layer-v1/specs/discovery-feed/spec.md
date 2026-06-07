## MODIFIED Requirements

### Requirement: Section 1 — Emotional space curation
The system SHALL generate space curation cards using scene-first resolution: (1) resolve scene candidates from the user's current emotion via `emotion_scene_rules`, (2) match real places to each scene via `ScenePlaceMatcher`, (3) bind cards to real `place_id` and `coordinates` when available. This section SHALL be rule-based with no LLM calls. Each card SHALL include `scene_id`, `emotion_rationale` (rendered template string), and optionally `place_id` and `coordinates`.

#### Scenario: Space curation from emotion input with real places
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7 and user location is available
- **THEN** `space_curation` returns 2-3 cards where each card has `place_id`, `coordinates`, `scene_id`, `emotion_rationale`, and `title` referencing real nearby places matched to the resolved scene (e.g., "安静恢复" scene → quiet cafe near user)

#### Scenario: Space curation without user location
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7 but no user location is available
- **THEN** `space_curation` returns 2-3 scene archetype cards with `scene_id` and `emotion_rationale` but without `place_id` or `coordinates` (backward compatible)

#### Scenario: Space curation uses scene-place matching
- **WHEN** space curation cards are generated
- **THEN** each card contains `scene_id`, `scene_name`, `emotion_rationale`, `tags`, `match_score`, and optionally `place_id` and `coordinates` derived from scene-place matching

#### Scenario: No emotion context available
- **WHEN** no emotion context is available (no current or recent emotion data)
- **THEN** `space_curation` returns a default set of 2-3 cards for universally low-pressure scenes (quiet_recovery, gentle_walk) with coordinates when location is available

#### Scenario: Low-confidence scene resolution
- **WHEN** the top scene candidate has confidence below 0.3
- **THEN** `space_curation` uses the default scene "quiet_recovery" and logs the low-confidence case
