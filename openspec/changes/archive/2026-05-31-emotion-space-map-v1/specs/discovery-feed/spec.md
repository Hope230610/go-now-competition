## MODIFIED Requirements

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

### Requirement: Discovery feed endpoint
The system SHALL expose `GET /api/v1/discovery/feed` that returns a hybrid emotional discovery feed with three sections. User identity SHALL be resolved from middleware-injected `request.state.user_id`. The response schema SHALL include `emotion_space_dimensions` containing the user's current need vector, atmosphere preference, and graph traversal depth for debugging.

#### Scenario: Full feed for user with history
- **WHEN** a user with completed outings requests the discovery feed
- **THEN** the response contains `space_curation` (Section 1), `ambient_memory` (Section 2), `contextual_suggestion` (Section 3), and `emotion_space_dimensions` (debug info)

#### Scenario: Feed for new user without history
- **WHEN** a user with no completed outings requests the discovery feed
- **THEN** the response contains `space_curation` (Section 1), `ambient_memory: null` (Section 2), `contextual_suggestion` (Section 3), and `emotion_space_dimensions` with default values

## ADDED Requirements

### Requirement: Discovery feed emotion space dimensions
The `DiscoveryFeedResponse` schema SHALL include an `emotion_space_dimensions` field containing: `need_vector` (object with recovery/exploration/connection/release scores from current EmotionAnalysis), `atmosphere_preference` (the user's desired atmosphere group derived from valence/arousal), `graph_traversal_summary` (object with {needs_resolved: int, scenes_matched: int, places_scored: int, top_path: string}).

#### Scenario: Emotion space dimensions for active user
- **WHEN** a user with a current emotion state requests the discovery feed
- **THEN** emotion_space_dimensions.need_vector reflects the current emotion-to-need mapping (e.g., {"recovery": 0.9, "exploration": 0.1, "connection": 0.3, "release": 0.2})

#### Scenario: Emotion space dimensions for cold-start user
- **WHEN** a user without prior emotion data requests the discovery feed
- **THEN** emotion_space_dimensions uses balanced defaults (all needs at 0.25) and atmosphere_preference is null
