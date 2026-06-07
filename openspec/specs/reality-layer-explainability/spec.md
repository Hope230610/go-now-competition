## ADDED Requirements

### Requirement: Reasoning chain structure
Every recommendation item and discovery feed card SHALL include a `reasoning_chain` JSON object containing: `emotion_tags` (array of input emotion tags), `emotion_intensity` (float), `scene_id` (resolved scene), `scene_name` (display name), `match_score` (float), `rationale_key` (string referencing a template).

#### Scenario: Recommendation includes reasoning chain
- **WHEN** a recommendation is generated for a user with emotion "疲劳" (intensity 7) resolved to scene "quiet_recovery"
- **THEN** the recommendation item includes reasoning_chain: {"emotion_tags": ["疲劳"], "emotion_intensity": 7, "scene_id": "quiet_recovery", "scene_name": "安静恢复", "match_score": 0.85, "rationale_key": "fatigue_to_quiet_recovery"}

#### Scenario: Discovery card includes reasoning chain
- **WHEN** a discovery feed card is generated from scene "gentle_walk" matched to a park
- **THEN** the card includes reasoning_chain with scene_id "gentle_walk" and the park's match_score

### Requirement: Rationale template system
The system SHALL maintain a `rationale_templates` registry mapping `rationale_key` to display templates. Templates SHALL use Mustache-style placeholders for: `{emotion_label}`, `{scene_name}`, `{place_name}`, `{need_description}`. Templates SHALL be available in Chinese (default) and English.

#### Scenario: Template rendering
- **WHEN** rationale_key "fatigue_to_quiet_recovery" is rendered with emotion_label="疲劳", scene_name="安静恢复"
- **THEN** the output is "你现在感到疲劳，适合找一个安静恢复的空间坐一会儿"

#### Scenario: Missing template fallback
- **WHEN** a rationale_key has no matching template
- **THEN** the system uses a generic template: "根据你当前的情绪状态，推荐这个适合的空间"

### Requirement: Explainability in recommendation response
The recommendation API response SHALL include the reasoning chain for each recommended item. The `recommendation_items` array SHALL be extended with a `reasoning_chain` field (nullable for backward compatibility).

#### Scenario: Recommendation API returns reasoning
- **WHEN** `POST /sessions/{id}/recommendations` is called and recommendations are generated
- **THEN** each item in the response includes reasoning_chain with scene resolution data

#### Scenario: Backward-compatible response
- **WHEN** a client that does not expect reasoning_chain receives the response
- **THEN** the reasoning_chain field is present but does not break existing parsing (additive field)

### Requirement: Explainability in discovery feed
The discovery feed response SHALL include reasoning chain data for space_curation cards. Each card SHALL include `scene_id` and `emotion_rationale` (rendered template string).

#### Scenario: Feed card with rationale
- **WHEN** a space_curation card is generated for emotion "疲劳" → scene "quiet_recovery" → place "静安咖啡馆"
- **THEN** the card includes scene_id "quiet_recovery" and emotion_rationale "你现在感到疲劳，适合找一个安静恢复的空间坐一会儿"

### Requirement: Explainability audit trail
The system SHALL store the complete reasoning chain for every recommendation in the `recommendation_explainability` table for audit and analytics. Records SHALL link to the session_id, recommendation_item_id, and scene_resolution_log_id.

#### Scenario: Explainability record persisted
- **WHEN** a recommendation is generated with reasoning chain
- **THEN** a recommendation_explainability record is created linking session, item, and scene resolution log

#### Scenario: Explainability queryable for analytics
- **WHEN** `GET /api/v1/analytics/recommendation-reasons` is called with date range
- **THEN** the system returns aggregated counts of scene_ids and rationale_keys for the period
