## ADDED Requirements

### Requirement: Emotion-to-scene mapping rules
The system SHALL maintain a `emotion_scene_rules` table that maps emotion tags to scene candidates with base confidence scores. Each rule SHALL have: `emotion_tag` (string), `intensity_min` (float, 0-10), `intensity_max` (float, 0-10), `scene_id` (FK to scenes), `base_confidence` (float, 0.0-1.0), `weight` (float, default 1.0).

#### Scenario: Rule created for fatigue → quiet_recovery
- **WHEN** a rule is created mapping emotion_tag "疲劳", intensity_range [5, 10], scene_id "quiet_recovery", base_confidence 0.85
- **THEN** the rule is persisted and used during scene resolution

#### Scenario: Overlapping intensity ranges allowed
- **WHEN** two rules exist for the same emotion_tag with overlapping intensity ranges mapping to different scenes
- **THEN** both scenes are returned as candidates during resolution, ranked by confidence × weight

### Requirement: Deterministic scene resolution
The system SHALL resolve scene candidates using the following algorithm:
1. Collect all emotion tags from the user's emotion analysis
2. For each tag, find matching rules by emotion_tag and intensity range
3. Compute candidate score = base_confidence × weight × intensity_factor
4. Deduplicate across emotion tags (sum scores for same scene_id from different tags)
5. Rank candidates by total score descending
6. Return top 3 candidates with scores

#### Scenario: Single emotion produces multiple scene candidates
- **WHEN** emotion analysis returns tag "疲劳" with intensity 7
- **AND** rules map "疲劳" [5-10] to "quiet_recovery" (0.85) and "comfort_food" (0.45)
- **THEN** resolution returns [{"scene_id": "quiet_recovery", "score": 0.85}, {"scene_id": "comfort_food", "score": 0.45}]

#### Scenario: Multiple emotions combine scores
- **WHEN** emotion analysis returns tags "疲劳" (intensity 7) and "孤独" (intensity 6)
- **AND** "疲劳" maps to "quiet_recovery" (0.85) and "孤独" maps to "people_watching" (0.60)
- **THEN** resolution returns both scenes ranked by their respective scores

#### Scenario: No matching rules
- **WHEN** emotion analysis returns a tag with no matching rules in the rules table
- **THEN** resolution returns the default scene candidate "quiet_recovery" with score 0.3 (fallback)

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
