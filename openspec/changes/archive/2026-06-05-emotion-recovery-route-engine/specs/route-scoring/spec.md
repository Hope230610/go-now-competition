## MODIFIED Requirements

### Requirement: Seven-dimension route scoring
The system SHALL score each route using seven weighted dimensions. The default weights SHALL be: Recovery Fit (0.30), Emotion Fit (0.20), Distance Cost (0.10), Time Cost (0.10), Crowd Risk (0.10), Preference Match (0.10), Novelty (0.10). The final score SHALL be the weighted sum of all dimension scores, each normalized to 0.0–1.0. The system SHALL support a `RECOVERY_FIRST` preset with these weights, distinct from the legacy equal-weight preset.

#### Scenario: Recovery-first weight configuration
- **WHEN** the RECOVERY_FIRST preset is active
- **THEN** the weights SHALL be: recovery_fit=0.30, emotion_fit=0.20, distance_cost=0.10, time_cost=0.10, crowd_risk=0.10, preference_match=0.10, novelty=0.10

#### Scenario: Weighted score computation
- **WHEN** a route has Recovery Fit=0.9, Emotion Fit=0.85, Distance Cost=0.7, Time Cost=0.6, Crowd Risk=0.5, Preference Match=0.4, Novelty=0.3
- **THEN** the final score SHALL be 0.9×0.30 + 0.85×0.20 + 0.7×0.10 + 0.6×0.10 + 0.5×0.10 + 0.4×0.10 + 0.3×0.10 = 0.66

#### Scenario: Perfect route scoring
- **WHEN** a route scores 1.0 on all seven dimensions
- **THEN** the final route score SHALL be 1.0

### Requirement: Recovery Value dimension
The system SHALL compute Recovery Fit (renamed from Recovery Value) based on: (1) the alignment between the route's scene progression and the RecoveryGoal's ideal scene sequence, and (2) the SceneProfile-to-RecoveryGoal affinity at each stop. The dimension score SHALL be the weighted average of sequence alignment (40%) and per-stop affinity (60%).

#### Scenario: High recovery fit route
- **WHEN** a RESTORE_ENERGY route has stops with scene profiles scoring [0.9, 0.8, 0.75] affinity to the goal
- **THEN** Recovery Fit SHALL be >= 0.7

#### Scenario: Low recovery fit route
- **WHEN** a RESTORE_ENERGY route has stops with scene profiles scoring [0.3, 0.2, 0.4] affinity to the goal
- **THEN** Recovery Fit SHALL be <= 0.4

#### Scenario: Clear recovery arc
- **WHEN** a fatigue route progresses from rest (0.9) → light_activity (0.7) → restorative (0.8) AND scene profiles align with RESTORE_ENERGY
- **THEN** Recovery Fit SHALL be above 0.7

#### Scenario: Flat emotional arc
- **WHEN** all stops have similar emotional profiles and low goal affinity
- **THEN** Recovery Fit SHALL be below 0.4

## REMOVED Requirements

### Requirement: Seven-dimension route scoring (legacy weights)
**Reason**: Replaced by recovery-first weight configuration. The legacy equal-weight scoring (recovery_value=0.10) is superseded by the RECOVERY_FIRST preset (recovery_fit=0.30).
**Migration**: Use the RECOVERY_FIRST preset via `ScoringWeights(recovery_fit=0.30, emotion_fit=0.20, ...)`. The legacy preset remains available as `ScoringWeights()` for backward compatibility with the `/routes/plan` endpoint.
