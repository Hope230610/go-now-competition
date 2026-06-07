## ADDED Requirements

### Requirement: Scene resolution pipeline stage
The system SHALL insert a `scene_resolution` stage into the orchestration pipeline between `scenario_reasoning` and `recommendation_generation`. The stage SHALL accept emotion analysis output + scenario context and produce ranked scene candidates.

#### Scenario: Scene resolution in pipeline
- **WHEN** the orchestration pipeline processes a session after scenario reasoning completes
- **THEN** scene_resolution runs and produces scene candidates before recommendation generation begins

#### Scenario: Scene resolution with emotion and scenario context
- **WHEN** emotion analysis returns "疲劳" (intensity 7) and scenario context includes time_of_day "evening", weather "rainy"
- **THEN** scene resolution considers both emotion mapping and scenario context to rank scene candidates

### Requirement: Scene context propagation
The resolved scene candidates SHALL be propagated to the recommendation generation stage via the session context. The `EmotionSession` context SHALL include a `scene_resolution` field containing the top scene candidates and their scores.

#### Scenario: Recommendation uses scene context
- **WHEN** recommendation generation runs and scene_resolution is present in session context
- **THEN** the recommendation engine uses scene candidates to filter and rank places

#### Scenario: Recommendation without scene resolution
- **WHEN** scene_resolution is not present in session context (backward compatibility)
- **THEN** recommendation generation falls back to existing emotion-to-place matching

### Requirement: Discovery feed scene integration
The discovery feed generation service SHALL use scene resolution to produce space_curation cards. The feed service SHALL: (1) resolve scene from user's current/recent emotion, (2) call ScenePlaceMatcher for each resolved scene, (3) bind cards to real places when available.

#### Scenario: Feed with scene-resolved cards
- **WHEN** discovery feed is requested and user has emotion context
- **THEN** space_curation cards are generated via scene resolution with real place binding

#### Scenario: Feed fallback without emotion
- **WHEN** discovery feed is requested and no emotion context is available
- **THEN** the feed returns default scene cards (quiet_recovery, gentle_walk) with nearby places

### Requirement: Pipeline stage error handling
If scene resolution fails (e.g., registry unavailable, rule table empty), the pipeline SHALL continue to recommendation generation using the existing emotion-to-place fallback. The failure SHALL be logged but SHALL NOT block the recommendation.

#### Scenario: Scene resolution failure graceful degradation
- **WHEN** scene resolution throws an exception during pipeline execution
- **THEN** the pipeline logs the error, sets scene_resolution to null in context, and continues to recommendation generation

#### Scenario: Empty rule table fallback
- **WHEN** scene resolution finds no matching rules for the user's emotion tags
- **THEN** the system uses the default scene "quiet_recovery" with base confidence 0.3

### Requirement: Scene feedback loop
The system SHALL use recommendation feedback signals to refine scene-place associations. When a user provides positive feedback on a recommendation, the system SHALL reinforce the scene_place affinity for the associated scene. When feedback is negative, the affinity SHALL be decayed.

#### Scenario: Positive feedback reinforces affinity
- **WHEN** a user likes a recommendation linked to scene "quiet_recovery" and place "cafe_001"
- **THEN** the place_scenes affinity for (cafe_001, quiet_recovery) is increased by 0.05 (capped at 1.0)

#### Scenario: Negative feedback decays affinity
- **WHEN** a user dislikes a recommendation linked to scene "gentle_walk" and place "park_002"
- **THEN** the place_scenes affinity for (park_002, gentle_walk) is decreased by 0.03 (floored at 0.1)
