## ADDED Requirements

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

### Requirement: Confidence model
Each resolved scene candidate SHALL carry a `confidence` score between 0.0 and 1.0. Confidence SHALL be computed as: `base_confidence × intensity_match_factor × emotion_clarity_factor`. Where intensity_match_factor is 1.0 when intensity is centered in the rule's range, decaying to 0.7 at range boundaries, and emotion_clarity_factor is derived from the emotion analysis confidence.

#### Scenario: High-confidence resolution
- **WHEN** emotion analysis returns "疲劳" at intensity 7 with analysis confidence 0.9
- **AND** rule maps [5-10] with base_confidence 0.85
- **THEN** candidate confidence = 0.85 × 1.0 × 0.9 = 0.765

#### Scenario: Low-confidence analysis reduces candidate confidence
- **WHEN** emotion analysis returns "疲劳" at intensity 7 with analysis confidence 0.4
- **AND** rule maps [5-10] with base_confidence 0.85
- **THEN** candidate confidence = 0.85 × 1.0 × 0.4 = 0.34

### Requirement: Scene resolution logging
The system SHALL log every scene resolution decision with: input emotion tags, intensity values, matched rules, candidate scores, and final ranked list. Logs SHALL be stored in the `scene_resolution_logs` table for analytics and rule tuning.

#### Scenario: Resolution logged for audit
- **WHEN** scene resolution runs for a session with emotion tags ["疲劳", "压力"]
- **THEN** a resolution log record is created with input tags, matched rules, and output candidates

#### Scenario: Low-confidence resolution flagged
- **WHEN** the top scene candidate has confidence below 0.3
- **THEN** the resolution log record includes a `low_confidence` flag for monitoring
