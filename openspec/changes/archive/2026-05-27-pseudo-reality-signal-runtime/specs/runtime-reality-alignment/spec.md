## MODIFIED Requirements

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
