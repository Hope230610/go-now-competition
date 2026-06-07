## MODIFIED Requirements

### Requirement: Unified recommendation score formula
The system SHALL compute a single `RecommendationScore` from affinity, need match, atmosphere fit, preference, popularity, freshness, distance decay, confidence, AND emotion_tag_fit. The `emotion_tag_fit` component measures alignment between the user's emotional context and the place's `contextual_attrs` from the place emotion tags system.

#### Scenario: Score with emotion tag fit
- **WHEN** a place has `contextual_attrs: {atmosphere: "quiet", crowd_level: "sparse", setting: "nature"}` and the user's consensus emotion is "anxious" with need_vector showing high recovery
- **THEN** the `emotion_tag_fit` component SHALL score above 0.7 (quiet + sparse + nature strongly supports anxiety recovery), contributing to the final `RecommendationScore`

#### Scenario: Score without place emotion tags
- **WHEN** a place has no `contextual_attrs` or empty `contextual_attrs`
- **THEN** the `emotion_tag_fit` component SHALL default to 0.5 (neutral) and the score SHALL degrade gracefully using other components

### Requirement: Score component definitions
The system SHALL define how each of the seven score dimensions is computed, with defaults for cold-start and missing data. The `emotion_tag_fit` dimension SHALL be computed as the weighted average of sub-scores for atmosphere match, crowd level match, setting match, and noise level match, each derived from the user's emotional needs and the place's `contextual_attrs`.

#### Scenario: Emotion tag fit computation
- **WHEN** computing `emotion_tag_fit` for a user with emotion "anxious" (high recovery need) and a place with `contextual_attrs`
- **THEN** the system SHALL: (1) map "anxious" to need preferences (prefers quiet, sparse, nature, low_noise), (2) score each contextual_attr dimension against preferences (0.0-1.0), (3) compute weighted average with configurable per-dimension weights

#### Scenario: Cold-start emotion tag fit
- **WHEN** no user preference history exists
- **THEN** the system SHALL use emotion-to-need defaults from the emotion taxonomy for `emotion_tag_fit` computation

### Requirement: Adaptive weight extension
The system SHALL adjust weights based on user preference signals, behavioral state, and governance constraints (no weight above 0.40). The `emotion_tag_fit` weight SHALL be adjustable within the same governance constraints, with a default weight of 0.12.

#### Scenario: Emotion tag fit weight governance
- **WHEN** weight governance processes the `emotion_tag_fit` weight
- **THEN** it SHALL enforce the same constraints as other components: weight between 0.0 and 0.40, total weight sum at 0.95, and audit-log any weight changes

#### Scenario: Feedback-driven weight adjustment
- **WHEN** a user consistently selects recommendations where `emotion_tag_fit` was the dominant differentiator (top-scoring component in score_breakdown)
- **THEN** the adaptive weight system MAY increase the `emotion_tag_fit` weight by up to 0.03 per feedback cycle, subject to governance constraints
