## MODIFIED Requirements

### Requirement: Emotion-to-scene mapping rules
The system SHALL maintain a rules table mapping emotion tags to scene candidates with confidence scores by intensity range. When multi-model consensus is available, the mapping rules SHALL use the consensus emotion label and intensity as input, incorporating the consensus confidence as an additional weighting factor in the confidence model.

#### Scenario: Mapping with consensus input
- **WHEN** a multi-model consensus result is available with `final_emotion: "anxious"` and `final_confidence: 0.85`
- **THEN** the scene mapping rules SHALL use "anxious" as the emotion tag and multiply the base scene confidence by `min(1.0, consensus_confidence)` to produce a consensus-adjusted scene confidence

#### Scenario: Mapping with degraded consensus
- **WHEN** consensus is degraded (`consensus_degraded: true`) and a single-model result is used
- **THEN** the scene mapping rules SHALL behave identically to the current single-model path with no confidence adjustment

### Requirement: Deterministic scene resolution
The system SHALL resolve top 3 scene candidates by collecting emotion tags, matching rules, computing/deduplicating/ranking scores. When multi-model consensus produces secondary emotions from different providers, those secondary emotions SHALL be included as additional input tags for scene resolution, expanding the candidate pool.

#### Scenario: Secondary emotion expansion
- **WHEN** consensus result has `final_emotion: "anxious"` and provider votes show secondary emotions ["tired", "restless", "bored"]
- **THEN** the scene resolution SHALL include "tired" and "restless" as supplementary emotion tags (only those appearing in 2+ providers) to generate additional scene candidates

#### Scenario: No secondary emotions
- **WHEN** consensus result has no secondary emotions or only single-model secondary emotions
- **THEN** the scene resolution SHALL proceed with only the primary emotion tag, matching current behavior
