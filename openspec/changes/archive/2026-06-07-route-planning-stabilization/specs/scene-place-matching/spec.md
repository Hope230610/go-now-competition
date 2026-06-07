## MODIFIED Requirements

### Requirement: Place matching result structure
The `ScenePlaceMatcher` SHALL return results as a ranked list of `ScoredPlace` objects containing: `place_id`, `scene_id`, `recommendation_score`, `score_breakdown` (JSONB with all component values, weights, and contributions), `place_name`, `coordinates`, `atmosphere_id`, `need_scores`. The `score_breakdown` dict MUST include `price_level` and `weather_suitability` keys so that downstream filters in CandidateRetriever can consume them.

#### Scenario: score_breakdown includes price_level
- **WHEN** ScenePlaceMatcher scores a POI with price_tier="$$"
- **THEN** score_breakdown MUST contain key "price_level" with value 2 (numeric mapping of "$"→1, "$$"→2, "$$$"→3, default→2)

#### Scenario: score_breakdown includes weather_suitability
- **WHEN** ScenePlaceMatcher scores a POI that is indoor
- **THEN** score_breakdown MUST contain key "weather_suitability" with value based on indoor_outdoor tag (indoor→0.9, outdoor→0.5, mixed→0.7, unknown→0.6)

#### Scenario: Match results include full score breakdown
- **WHEN** scene-place matching produces a result for a cafe
- **THEN** the result includes score_breakdown with all existing keys plus price_level and weather_suitability

#### Scenario: Top-N results returned
- **WHEN** matching is called with limit=3
- **THEN** the matcher returns the top 3 places by recommendation_score, excluding scores below 0.15
