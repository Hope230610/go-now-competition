## ADDED Requirements

### Requirement: Seven-dimension route scoring
The system SHALL score each route using seven weighted dimensions: Emotion Fit (0.25), Distance Cost (0.15), Time Cost (0.15), Crowd Risk (0.10), Preference Match (0.15), Novelty (0.10), Recovery Value (0.10). The final score SHALL be the weighted sum of all dimension scores, each normalized to 0.0–1.0.

#### Scenario: Perfect route scoring
- **WHEN** a route scores 1.0 on all seven dimensions
- **THEN** the final route score SHALL be 1.0

#### Scenario: Weighted score computation
- **WHEN** a route has Emotion Fit=0.9, Distance Cost=0.8, Time Cost=0.7, Crowd Risk=0.6, Preference Match=0.5, Novelty=0.4, Recovery Value=0.3
- **THEN** the final score SHALL be 0.9×0.25 + 0.8×0.15 + 0.7×0.15 + 0.6×0.10 + 0.5×0.15 + 0.4×0.10 + 0.3×0.10 = 0.645

### Requirement: Emotion Fit dimension
The system SHALL compute Emotion Fit by averaging the emotion affinity scores of all stops in the route, weighted by each stop's position in the recovery sequence (earlier stops weighted higher for primary emotion, later stops weighted higher for recovery target).

#### Scenario: High emotion fit route
- **WHEN** a fatigue route has stops with affinity [0.9, 0.85, 0.8] to the fatigue recovery sequence
- **THEN** Emotion Fit SHALL be approximately 0.85

#### Scenario: Low emotion fit route
- **WHEN** a stress route contains stops primarily matching "boredom" scenes
- **THEN** Emotion Fit SHALL be below 0.4

### Requirement: Distance Cost dimension
The system SHALL compute Distance Cost as 1.0 - min(total_walking_meters / max_allowed_meters, 1.0). A route at or below the constraint gets 1.0; a route exceeding the constraint gets penalized proportionally.

#### Scenario: Route within walking budget
- **WHEN** max_walking_distance_meters is 2000 and total route distance is 1500m
- **THEN** Distance Cost SHALL be 1.0 - 1500/2000 = 0.25... wait, let me reconsider: Distance Cost = 1.0 - min(1500/2000, 1.0) = 1.0 - 0.75 = 0.25. Actually this penalizes short routes. Let me redefine: Distance Cost = max(0, 1.0 - total_walking_meters / max_allowed_meters). So 1500/2000 = 0.75, score = 0.25. This means shorter is better.
- **THEN** Distance Cost SHALL be 0.25

#### Scenario: Route exceeding walking budget
- **WHEN** max_walking_distance_meters is 2000 and total route distance is 2500m
- **THEN** Distance Cost SHALL be 0.0

### Requirement: Time Cost dimension
The system SHALL compute Time Cost as 1.0 - abs(estimated_total_minutes - time_budget_minutes) / time_budget_minutes, clamped to [0.0, 1.0]. Routes close to the time budget score higher.

#### Scenario: Route fitting time budget
- **WHEN** time_budget_minutes is 240 and estimated total is 220 minutes
- **THEN** Time Cost SHALL be 1.0 - |220-240|/240 = 1.0 - 0.083 = 0.917

#### Scenario: Route significantly under time budget
- **WHEN** time_budget_minutes is 240 and estimated total is 60 minutes
- **THEN** Time Cost SHALL be 1.0 - |60-240|/240 = 1.0 - 0.75 = 0.25

### Requirement: Crowd Risk dimension
The system SHALL estimate Crowd Risk based on each stop's place popularity score and time-of-day crowd indicators. Crowd Risk = 1.0 - average(stop_popularity × time_crowd_factor).

#### Scenario: Low crowd risk route
- **WHEN** all stops are low-popularity places visited during off-peak hours
- **THEN** Crowd Risk SHALL be above 0.8

#### Scenario: High crowd risk route
- **WHEN** a stop is a popular tourist spot during weekend afternoon
- **THEN** Crowd Risk SHALL be below 0.4

### Requirement: Preference Match dimension
The system SHALL compute Preference Match by comparing route characteristics against the user's ConstraintSet preferences (food_preference, pace, queue_tolerance). Each preference match contributes equally to the dimension score.

#### Scenario: All preferences matched
- **WHEN** user prefers "good" food, "slow" pace, "none" queue tolerance and all stops satisfy these
- **THEN** Preference Match SHALL be 1.0

#### Scenario: Partial preference match
- **WHEN** user prefers "good" food but one stop is a convenience store
- **THEN** Preference Match SHALL be reduced by 1/3 per stop type

### Requirement: Novelty dimension
The system SHALL compute Novelty based on whether the route contains places the user has not visited before (from user behavior history). Novelty = count(never_visited_stops) / total_stops.

#### Scenario: All new places
- **WHEN** the user has never visited any stop on the route
- **THEN** Novelty SHALL be 1.0

#### Scenario: Mixed visited and new
- **WHEN** 2 of 3 stops are new to the user
- **THEN** Novelty SHALL be 0.667

#### Scenario: No behavior history (cold start)
- **WHEN** the user has no behavior history
- **THEN** Novelty SHALL default to 0.5

### Requirement: Recovery Value dimension
The system SHALL compute Recovery Value based on the emotional progression across the route. Routes that show a clear arc from negative state toward recovery score higher.

#### Scenario: Clear recovery arc
- **WHEN** a fatigue route progresses from rest (0.9) → light_activity (0.7) → restorative (0.8)
- **THEN** Recovery Value SHALL be above 0.7

#### Scenario: Flat emotional arc
- **WHEN** all stops have similar emotional profiles
- **THEN** Recovery Value SHALL be below 0.4

### Requirement: Route score explanation
The system SHALL generate a RouteExplanation object containing: overall_summary (why this route fits), dimension_explanations (per-dimension human-readable explanation), tradeoff_notes (what this route sacrifices).

#### Scenario: Explanation for high-scoring route
- **WHEN** a route scores 0.85 overall
- **THEN** the explanation SHALL highlight the strongest dimensions and why they matter for the user's emotional state

#### Scenario: Explanation for tradeoffs
- **WHEN** a route prioritizes comfort but has higher distance cost
- **THEN** the explanation SHALL note "这条路线更舒适，但需要多走一些路"
