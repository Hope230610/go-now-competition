## ADDED Requirements

### Requirement: Reality calibration signal
The system SHALL compare longitudinal predictions against actual user behavior to detect self-reinforcing learning loops. A `BehavioralCalibrationRecord` SHALL be created weekly, comparing: predicted emotional state vs. actual, predicted environment preference vs. actual choices, predicted temporal pattern vs. actual session times. **Additionally**, the system SHALL incorporate per-session RRS values as inputs to weekly calibration scoring.

#### Scenario: Prediction matches reality
- **WHEN** the system predicted the user would prefer outdoor spaces and the user chose outdoor spaces in 4 of 5 sessions
- **THEN** reality_calibration_score SHALL be 0.8 (high alignment)

#### Scenario: Prediction diverges from reality
- **WHEN** the system predicted the user would prefer quiet spaces but the user chose social spaces in 3 of 4 sessions
- **THEN** reality_calibration_score SHALL be 0.25 (low alignment) and a divergence alert SHALL be logged

#### Scenario: RRS enriches weekly calibration
- **WHEN** the weekly calibration runs and the user has `RealityReconnectionScore` records for 3+ sessions in the calibration window
- **THEN** the system SHALL compute `avg_rrs` across those sessions and store it in `BehavioralCalibrationRecord.metadata_` as an additional signal for divergence detection

#### Scenario: RRS trend detects early divergence
- **WHEN** weekly avg_rrs shows a declining trend (current week < previous week - 0.15) while comfort_score is rising
- **THEN** the system SHALL flag this as a "comfort-activation divergence" even if the existing 3-week threshold has not been met

### Requirement: User correction signal integration
The system SHALL treat explicit user corrections as ground truth that overrides longitudinal predictions. Correction signals include: dismissal of recommended environment type, negative feedback on recommendation, explicit "not helpful" response, and abandonment of recommended activity.

#### Scenario: Dismissal overrides prediction
- **WHEN** the system predicts high affinity for park recommendations based on long-term signals, but the user dismisses 3 consecutive park recommendations
- **THEN** the park affinity signal SHALL decay faster (×2 decay rate) until predictions realign with behavior

#### Scenario: Positive feedback confirms prediction
- **WHEN** the system predicts high affinity for cafe recommendations and the user provides positive feedback on a cafe recommendation
- **THEN** the cafe affinity signal confidence SHALL be reinforced (×1.1 multiplier on confidence update)

### Requirement: Confidence decay on prediction divergence
When longitudinal predictions diverge from actual user behavior, the system SHALL apply accelerated confidence decay to the diverging signals. Decay acceleration SHALL be proportional to divergence magnitude.

#### Scenario: Moderate divergence accelerates decay
- **WHEN** reality_calibration_score is 0.5 (moderate divergence) for environment preference
- **THEN** affected signals SHALL have their decay rate multiplied by 1.5

#### Scenario: Severe divergence triggers reset
- **WHEN** reality_calibration_score is below 0.2 for 3 consecutive weekly calibrations
- **THEN** affected signals SHALL be reset to observation_count=0, confidence=0.0 (cold start for that signal category)

### Requirement: Self-reinforcing loop detection
The system SHALL detect self-reinforcing loops where the system recommends X because it thinks the user likes X, and the user interacts with X only because it was recommended. Detection SHALL use the ratio of system-initiated vs. user-initiated interactions with a signal's environment type.

#### Scenario: Loop detected — system-driven interaction
- **WHEN** 90% of the user's interactions with outdoor places occur only after system recommendations (vs. organic saves/visits)
- **THEN** a self_reinforcing_loop alert SHALL be logged and outdoor_affinity confidence SHALL be dampened (×0.7)

#### Scenario: No loop — organic preference
- **WHEN** the user independently saves outdoor places without system prompting, and also engages with outdoor recommendations
- **THEN** no loop SHALL be detected (organic interaction ratio > 0.3)

### Requirement: Uncertainty scoring
The system SHALL maintain an uncertainty score for each longitudinal signal. Uncertainty SHALL increase when: observation count is low, recent observations contradict older patterns, or temporal context is unusual. High uncertainty SHALL reduce the signal's influence on scoring.

#### Scenario: High uncertainty reduces signal weight
- **WHEN** a signal has uncertainty > 0.7 (due to contradictory recent observations)
- **THEN** its contribution to the PreferenceProfile SHALL be multiplied by (1 - uncertainty × 0.5)

#### Scenario: Low uncertainty allows full signal weight
- **WHEN** a signal has uncertainty < 0.2 (consistent observations)
- **THEN** its contribution to the PreferenceProfile SHALL use full weight

### Requirement: Behavioral verification loop
The system SHALL periodically verify that longitudinal learning produces better outcomes than a non-personalized baseline. Every 30 days, the system SHALL compute: average outcome_score for personalized recommendations vs. average outcome_score for random/baseline recommendations (using the sparse feedback available).

#### Scenario: Personalization outperforms baseline
- **WHEN** personalized recommendations have average outcome_score 0.4 and baseline has 0.3
- **THEN** longitudinal learning SHALL be validated as beneficial

#### Scenario: Personalization underperforms baseline
- **WHEN** personalized recommendations have average outcome_score 0.2 and baseline has 0.35
- **THEN** a warning SHALL be logged and longitudinal signal influence SHALL be dampened by 50% until next verification

### Requirement: Correction signal priority over longitudinal pattern
When a user's recent behavior contradicts a long-term longitudinal pattern, the system SHALL prioritize recent behavior (last 7 days) over long-term patterns for scoring decisions. Long-term patterns SHALL still be retained but with reduced influence.

#### Scenario: Recent behavior overrides long-term pattern
- **WHEN** long-term pattern suggests high outdoor_affinity (0.8) but user's last 7 days show 3 indoor saves and 0 outdoor interactions
- **THEN** scoring SHALL weight the 7-day behavior more heavily than the long-term signal

#### Scenario: Long-term pattern retained during override
- **WHEN** the override above occurs
- **THEN** the long-term signal SHALL NOT be deleted — it retains its value but with reduced scoring weight until behavior realigns

### Requirement: Reality alignment is per-user isolated
The system SHALL NOT use one user's calibration data or correction signals to influence another user's scoring.

#### Scenario: Individual calibration isolation
- **WHEN** computing reality calibration for user A
- **THEN** the system SHALL only use calibration records and correction signals belonging to user A
