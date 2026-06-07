## ADDED Requirements

### Requirement: Runtime metrics aggregation
The system SHALL aggregate runtime degradation metrics from BehaviorPolicyLog, UserBehaviorEvent, and RecommendationFeedback tables.

#### Scenario: Diversity entropy metric
- **WHEN** metrics are computed for a user
- **THEN** the diversity_entropy metric SHALL reflect the Shannon entropy of place_type distribution over the last N sessions

#### Scenario: Recommendation loop rate metric
- **WHEN** metrics are computed for a user
- **THEN** the recommendation_loop_rate SHALL be the ratio of sessions with repeated archetypes to total recent sessions

### Requirement: Runtime health API endpoint
The system SHALL expose GET /api/v1/runtime/health to return the current runtime health summary.

#### Scenario: Health check for active user
- **WHEN** GET /api/v1/runtime/health is called with a valid user context
- **THEN** the response SHALL contain health_score, flagged_degradation_signals, and per-metric values

### Requirement: Runtime loops API endpoint
The system SHALL expose GET /api/v1/runtime/loops to return detected recommendation loops.

#### Scenario: Loops query
- **WHEN** GET /api/v1/runtime/loops is called
- **THEN** the response SHALL contain a list of detected loops with archetype, session_count, and severity

### Requirement: Runtime diversity API endpoint
The system SHALL expose GET /api/v1/runtime/diversity to return diversity metrics.

#### Scenario: Diversity query
- **WHEN** GET /api/v1/runtime/diversity is called
- **THEN** the response SHALL contain diversity_entropy, place_type_distribution, and trend direction

### Requirement: Runtime drift API endpoint
The system SHALL expose GET /api/v1/runtime/drift to return prompt drift indicators.

#### Scenario: Drift query
- **WHEN** GET /api/v1/runtime/drift is called
- **THEN** the response SHALL contain prompt_stability_score and recent_input_output_pairs with consistency flags
