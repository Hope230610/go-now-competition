## ADDED Requirements

### Requirement: Pending evaluation created on recommendation
The system SHALL create a `PendingEvaluation` record for each recommendation item at the time of recommendation persistence. The record SHALL track: recommendation_item_id, user_id, created_at, evaluation_window (24h or 7d), status (pending/completed/skipped), and valence_at_recommendation (the user's emotion valence at recommendation time).

#### Scenario: Pending evaluation created at recommendation time
- **WHEN** a `RecommendationItem` is persisted by `PipelineAdapter._persist_results()`
- **THEN** a `PendingEvaluation` record SHALL be created in the same transaction with status=pending

#### Scenario: Pending evaluation captures baseline valence
- **WHEN** the pending evaluation is created
- **THEN** the `valence_at_recommendation` field SHALL be populated from the session's emotion analysis output

### Requirement: Delayed evaluation worker scans for due evaluations
The system SHALL run a delayed evaluation stage (via `CirculationJobQueue`) that scans for `PendingEvaluation` records where the evaluation window has elapsed (24h or 7d from `created_at`) and status=pending. Due evaluations SHALL be batched and processed asynchronously.

#### Scenario: 24h evaluation triggered
- **WHEN** 24 hours have elapsed since a pending evaluation was created
- **THEN** the evaluation worker SHALL process it, computing emotion_delta from the user's most recent session within the 48h window

#### Scenario: 7d evaluation triggered
- **WHEN** 7 days have elapsed since a pending evaluation was created
- **THEN** the evaluation worker SHALL attempt a second evaluation, incorporating any additional sessions in the 7d window

#### Scenario: No session within window skips evaluation
- **WHEN** the evaluation worker processes a due evaluation but no user session exists within the evaluation window
- **THEN** the evaluation SHALL be marked as status=skipped with confidence=0.0

### Requirement: Behavioral completion from passive events
The system SHALL detect behavioral completion by checking for passive behavior events associated with the recommendation: `route_clicked`, `app_reopened`, or `favorite_added` within 48 hours of recommendation time. The `BehavioralCompletionDetector` SHALL match against the recommendation's place_id.

#### Scenario: Route click indicates completion
- **WHEN** a `route_clicked` event is recorded for the recommended place within 48 hours
- **THEN** `behavioral_completion` SHALL be true

#### Scenario: Favorite without visit is not completion
- **WHEN** a `favorite_added` event is recorded but no `route_clicked` within 48 hours
- **THEN** `behavioral_completion` SHALL be false

#### Scenario: Dismissal is not completion
- **WHEN** a `recommendation_dismissed` event is recorded
- **THEN** `behavioral_completion` SHALL be false

### Requirement: Reward signal computation
The system SHALL compute a `RewardSignal` for each evaluated recommendation. The `reward_score ∈ [-1.0, +1.0]` SHALL be computed from weighted passive behavior signals:

Positive signals (add to score):
- `route_clicked`: +0.3
- `revisit_within_6h`: +0.4
- `favorite_added`: +0.2
- `emotional_improvement` (valence delta > 0.2): +0.3

Negative signals (subtract from score):
- `recommendation_dismissed`: -0.3
- `rapid_close` (< 5s dwell): -0.2
- `emotional_worsening` (valence delta < -0.2): -0.4

The final score SHALL be clamped to [-1.0, +1.0].

#### Scenario: Strong positive reward
- **WHEN** a user clicks the route, revisits within 6h, and shows emotional improvement
- **THEN** `reward_score` SHALL be 1.0 (clamped from 0.3 + 0.4 + 0.3 = 1.0)

#### Scenario: Neutral reward
- **WHEN** a user only opens the recommendation but takes no further action
- **THEN** `reward_score` SHALL be 0.0 (no positive or negative signals triggered)

#### Scenario: Strong negative reward
- **WHEN** a user dismisses the recommendation and shows emotional worsening
- **THEN** `reward_score` SHALL be -0.7 (clamped from -0.3 + -0.4 = -0.7)

### Requirement: Reward signal persistence
The system SHALL persist `RewardSignal` records with: recommendation_item_id, user_id, reward_score, component_signals (JSONB breakdown), computed_at, confidence. Reward signals SHALL be queryable by user_id for observability.

#### Scenario: Reward signal saved after evaluation
- **WHEN** an outcome evaluation completes
- **THEN** a `RewardSignal` record SHALL be created in the same transaction as the `OutcomeEvaluationRecord` update

#### Scenario: Reward signal is immutable
- **WHEN** a `RewardSignal` has been persisted
- **THEN** subsequent operations SHALL NOT modify it

### Requirement: Outcome evaluation feeds reward system
The `OutcomeEvaluationRecord.emotion_delta` and `BehavioralCompletionDetector` results SHALL feed into `RewardSignal` computation. The reward score combines explicit behavior signals with emotional outcome signals.

#### Scenario: Emotional outcome influences reward
- **WHEN** a recommendation has positive emotional outcome (emotion_delta > 0.3) but no route click
- **THEN** the reward score SHALL still be positive due to emotional improvement signal

#### Scenario: Route click with negative outcome
- **WHEN** a user clicks the route (behavioral completion) but emotional state worsens
- **THEN** the reward score SHALL be reduced by the negative emotional signal

### Requirement: Passive behavior event chain
The system SHALL track a minimal passive behavior chain per recommendation: `recommendation_generated` → `recommendation_opened` → `route_clicked` → `app_reopened` → `emotional_delta`. Each transition SHALL be recorded as a `UserBehaviorEvent` with the recommendation_item_id as reference.

#### Scenario: Full chain recorded
- **WHEN** a user opens, clicks route, leaves app, and returns with improved emotion
- **THEN** 4 behavior events SHALL be recorded in sequence with the same recommendation reference

#### Scenario: Chain broken at dismiss
- **WHEN** a user opens the recommendation and immediately dismisses
- **THEN** only `recommendation_opened` and `recommendation_dismissed` events SHALL be recorded

### Requirement: Evaluation is per-user isolated
The outcome evaluation and reward computation SHALL only use data from the user who received the recommendation. No cross-user reward signals SHALL be created.

#### Scenario: User A's reward does not affect user B
- **WHEN** computing reward signals for user A
- **THEN** the system SHALL only use user A's behavior events and emotional sessions
