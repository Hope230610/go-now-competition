## MODIFIED Requirements

### Requirement: Section 1 — Emotional space curation
The system SHALL generate space curation cards using the unified Emotion Space Map graph traversal: (1) resolve user's current emotion to needs via emotion_need_edges, (2) resolve needs to scenes via need_scene_edges, (3) match real places to each scene via the unified `EmotionSpaceScorer`, (4) bind cards to real `place_id` and `coordinates` when available. This section SHALL be rule-based with no LLM calls. Each card SHALL include `scene_id`, `atmosphere_id`, `emotion_rationale` (rendered template string from graph edge), `need_type`, and optionally `place_id` and `coordinates`. Each card SHALL additionally include `image_url` (from Place.photo_urls, first available), `atmosphere_description` (from Place.atmosphere_summary), and `avg_stay_minutes` (from Place) when the card is bound to a real place.

#### Scenario: Space curation from emotion input with real places
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7 and user location is available
- **THEN** `space_curation` returns 2-3 cards where each card has `place_id`, `coordinates`, `scene_id`, `atmosphere_id`, `need_type`, `emotion_rationale`, `match_score`, `title`, `image_url`, `atmosphere_description`, and `avg_stay_minutes` referencing real nearby places matched through the graph

#### Scenario: Space curation without user location
- **WHEN** the user's current emotion is "疲劳" (fatigue) with intensity 7 but no user location is available
- **THEN** `space_curation` returns 2-3 scene archetype cards with `scene_id`, `atmosphere_id`, `need_type`, `emotion_rationale`, and `atmosphere_description` but without `place_id`, `coordinates`, `image_url`, or `avg_stay_minutes`

#### Scenario: Space curation uses unified scoring
- **WHEN** space curation cards are generated
- **THEN** each card's `match_score` is computed by the `EmotionSpaceScorer` with full score_breakdown available in the API response

#### Scenario: No emotion context available
- **WHEN** no emotion context is available (no current or recent emotion data)
- **THEN** `space_curation` returns a default set of 2-3 cards for universally low-pressure scenes (quiet_recovery, gentle_walk) with coordinates and enriched fields when location is available

#### Scenario: Low-confidence scene resolution
- **WHEN** the top scene candidate has confidence below 0.3
- **THEN** `space_curation` uses the default scene "quiet_recovery" and logs the low-confidence case

### Requirement: Nearby places enrichment
The discovery feed's `nearby_places` section SHALL include `image_url`, `atmosphere_description`, and `avg_stay_minutes` fields sourced from the Place model for each result.

#### Scenario: Enriched nearby places
- **WHEN** the discovery feed returns nearby_places
- **THEN** each place entry includes `image_url` (first from Place.photo_urls or null), `atmosphere_description` (from Place.atmosphere_summary or null), and `avg_stay_minutes` (from Place.avg_stay_minutes or null)

#### Scenario: Nearby places with missing enrichment fields
- **WHEN** a Place record has no photo_urls or atmosphere_summary
- **THEN** the enrichment fields are null and the frontend falls back to visual defaults

### Requirement: Discovery feed preference awareness
The discovery feed SHALL incorporate user preference signals when ranking space curation and nearby places. Users with established preferences SHALL see places matching their historical patterns ranked higher.

#### Scenario: Preference-aware ranking
- **WHEN** a user has strong preference for "quiet_cafe" and the feed returns nearby_places
- **THEN** places matching the user's preferred scene types receive a ranking boost in the feed order

#### Scenario: Cold-start feed
- **WHEN** a user has < 5 sessions
- **THEN** the feed uses base ranking without preference adjustments
