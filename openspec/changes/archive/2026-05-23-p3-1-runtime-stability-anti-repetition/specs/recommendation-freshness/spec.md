## ADDED Requirements

### Requirement: Repetition score computation
The system SHALL compute a repetition score for each candidate archetype based on how frequently the same place_type has been recommended in the user's recent session history.

#### Scenario: High repetition (same type recommended 3+ times recently)
- **WHEN** the user received recommendations with the same place_type in 3 or more of the last 5 sessions
- **THEN** the repetition score for that place_type SHALL be ≥ 0.7

#### Scenario: Low repetition (diverse recent history)
- **WHEN** the user's last 5 sessions recommended 4 different place_types
- **THEN** the repetition score for any single place_type SHALL be ≤ 0.3

#### Scenario: Cold start (no history)
- **WHEN** the user has fewer than 3 completed sessions
- **THEN** the repetition score SHALL be 0.0 for all place_types

### Requirement: Diversity entropy calculation
The system SHALL compute Shannon entropy over the distribution of place_types in the user's last N sessions to measure behavioral diversity.

#### Scenario: High entropy (diverse recommendations)
- **WHEN** the user's last 10 sessions recommended place_types with uniform distribution
- **THEN** the diversity entropy SHALL be ≥ 0.8 (normalized to 0-1)

#### Scenario: Low entropy (collapsed recommendations)
- **WHEN** 80% of the user's last 10 sessions recommended the same place_type
- **THEN** the diversity entropy SHALL be ≤ 0.3

### Requirement: Freshness adjustment output
The RecommendationFreshnessService SHALL produce a FreshnessAdjustment containing repetition_penalty, diversity_boost, novelty_weight, and freshness_score for each scoring cycle.

#### Scenario: Normal freshness (no intervention needed)
- **WHEN** diversity entropy ≥ 0.6 and repetition score ≤ 0.4
- **THEN** repetition_penalty SHALL be 0.0, diversity_boost SHALL be 0.0, and freshness_score SHALL be ≥ 0.7

#### Scenario: Degraded freshness (intervention required)
- **WHEN** diversity entropy ≤ 0.3 or repetition score ≥ 0.7
- **THEN** repetition_penalty SHALL be ≥ 0.10, diversity_boost SHALL be ≥ 0.05, and freshness_score SHALL be ≤ 0.4

### Requirement: Integration with ScoringService
The ScoringService SHALL consume FreshnessAdjustment to modify candidate scoring by applying repetition_penalty as a subtractive term and diversity_boost as an additive term.

#### Scenario: Repeated type penalty applied
- **WHEN** a candidate archetype's place_type has repetition_score ≥ 0.7
- **THEN** the candidate's total score SHALL be reduced by the repetition_penalty value

#### Scenario: Diversity recovery boost applied
- **WHEN** the system detects diversity entropy ≤ 0.3
- **THEN** candidates with underrepresented place_types SHALL receive the diversity_boost additive bonus
