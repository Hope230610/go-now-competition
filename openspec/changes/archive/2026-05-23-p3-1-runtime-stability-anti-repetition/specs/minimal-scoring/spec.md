## MODIFIED Requirements

### Requirement: Deterministic scoring function
The system SHALL compute a deterministic score for each candidate archetype using a weighted sum that includes freshness and fatigue components. The scoring formula SHALL be: `0.25 × emotion_match + 0.20 × scenario_fit + 0.15 × behavioral_freshness + 0.15 × diversity_recovery + 0.10 × novelty_elasticity + 0.10 × context_relevance - repetition_penalty - fatigue_risk`.

#### Scenario: Cold start scoring (no feedback history)
- **WHEN** a user has no feedback history
- **THEN** the score is computed with behavioral_freshness defaulting to 0.5, repetition_penalty as 0.0, and fatigue_risk as 0.0

#### Scenario: Warm scoring with freshness adjustment
- **WHEN** a user has feedback history AND FreshnessService detects repetition
- **THEN** the score SHALL include a repetition_penalty of up to 0.15 subtracted from the total

### Requirement: History boost computation
The `history_boost` component SHALL be replaced by `behavioral_freshness`, which combines feedback success rate with novelty elasticity. Behavioral_freshness SHALL ramp from 0.0 to 0.15 based on data availability, incorporating both historical success and diversity signals.

#### Scenario: No history data
- **WHEN** the user has fewer than 10 feedbacks for the emotion→scenario pair
- **THEN** `behavioral_freshness` is 0.5 (neutral default)

#### Scenario: Sufficient history with diverse pattern
- **WHEN** the user has 50+ feedbacks with diverse place_type distribution AND 70% success rate
- **THEN** `behavioral_freshness` is `0.15 × 0.70 × diversity_entropy = 0.079`

#### Scenario: Sufficient history with collapsed pattern
- **WHEN** the user has 50+ feedbacks concentrated in one place_type AND 80% success rate
- **THEN** `behavioral_freshness` is `0.15 × 0.80 × 0.2 = 0.024` (low diversity suppresses freshness)

### Diversity enforcement in top-3
The scoring rerank SHALL ensure no two items in the top-3 share the same `activity_type`, AND shall apply the FreshnessService's diversity_boost to underrepresented types.

#### Scenario: Diversity rerank with freshness boost
- **WHEN** the top 3 scored candidates include two with the same activity_type AND diversity entropy is low
- **THEN** the lower-scored duplicate is replaced AND the replacement receives the diversity_boost bonus
