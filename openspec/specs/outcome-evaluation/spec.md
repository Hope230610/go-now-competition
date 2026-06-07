## ADDED Requirements

### Requirement: Outcome evaluation record creation
The system SHALL create an `OutcomeEvaluationRecord` for each ActionSession that reaches ARRIVED or ABANDONED state. The record SHALL capture: session_id, user_id, completion_level (0-3), reflection_score (nullable), emotion_delta (nullable), intervention_count, reentry_count, evaluation_time, and confidence.

#### Scenario: Record created on arrival
- **WHEN** an ActionSession transitions to ARRIVED state
- **THEN** an OutcomeEvaluationRecord SHALL be created with completion_level = 2

#### Scenario: Record created on reflection
- **WHEN** an ActionSession transitions to REFLECTED state
- **THEN** the OutcomeEvaluationRecord SHALL be updated with completion_level = 3 and the reflection score extracted from the reflection input

#### Scenario: Record created on abandonment
- **WHEN** an ActionSession transitions to ABANDONED state
- **THEN** an OutcomeEvaluationRecord SHALL be created with completion_level based on the last confirmed state (0 if never departed, 1 if departed but not arrived)

### Requirement: Completion level scoring
The system SHALL assign completion levels as: 0 = no_action (never departed), 1 = departed (departure confirmed but no arrival), 2 = arrived (arrival confirmed), 3 = reflected (reflection submitted). Completion level SHALL be updated as the session progresses but SHALL NOT decrease.

#### Scenario: Progress from navigating to arrived
- **WHEN** a session progresses from NAVIGATING → DEPARTED → ARRIVED
- **THEN** completion_level SHALL be updated from 0 → 1 → 2

#### Scenario: Completion level does not decrease
- **WHEN** a session is marked as arrived (level 2) but reflection is never submitted
- **THEN** completion_level SHALL remain at 2

### Requirement: Emotion delta computation
The system SHALL compute emotion_delta as the difference in valence between the user's emotion at recommendation time (from the originating EmotionSession) and the user's next session within 48 hours. If no follow-up session occurs within 48 hours, emotion_delta SHALL be null and confidence SHALL be reduced.

#### Scenario: Follow-up within 24 hours
- **WHEN** the user has a new EmotionSession within 24 hours of the action session
- **THEN** emotion_delta = next_session_valence - action_session_valence, confidence = 1.0

#### Scenario: Follow-up within 48 hours
- **WHEN** the user has a new EmotionSession within 24-48 hours of the action session
- **THEN** emotion_delta = next_session_valence - action_session_valence, confidence = 0.7

#### Scenario: No follow-up within 7 days
- **WHEN** the user has no EmotionSession within 7 days of the action session
- **THEN** no OutcomeEvaluationRecord SHALL be created for that action session

### Requirement: Intervention count tracking
The system SHALL count the total number of interventions delivered during an action session (including re-entry prompts and scheduler-triggered interventions). This count SHALL be stored in the OutcomeEvaluationRecord.

#### Scenario: Multiple interventions counted
- **WHEN** a session receives a departure_hesitation intervention and later an arrival_reflection intervention
- **THEN** intervention_count SHALL be 2

### Requirement: Reentry count tracking
The system SHALL count the number of times the user returned to the app with an unresolved session (re-entry events). This count SHALL be stored in the OutcomeEvaluationRecord.

#### Scenario: User returns twice before completing
- **WHEN** a user opens the app twice while a session is in NAVIGATING state before confirming departure
- **THEN** reentry_count SHALL be 2

### Requirement: Sparse feedback fallback
When fewer than 30% of completed ActionSessions have OutcomeEvaluationRecords with non-null emotion_delta, the system SHALL fall back to engagement-based signals (completion_level alone) with a confidence multiplier of 0.5 on all outcome scores.

#### Scenario: Abundant outcome data
- **WHEN** 50% of completed sessions have outcome evaluation records with emotion_delta
- **THEN** outcome scores SHALL use full confidence

#### Scenario: Sparse outcome data
- **WHEN** only 15% of completed sessions have outcome evaluation records with emotion_delta
- **THEN** outcome scores SHALL use completion-based fallback with confidence × 0.5

### Requirement: Outcome evaluation is per-user isolated
The system SHALL NOT use one user's outcome evaluation records to influence another user's scoring or calibration.

#### Scenario: Individual outcome isolation
- **WHEN** computing outcome-based adjustments for user A
- **THEN** the system SHALL only use OutcomeEvaluationRecords belonging to user A
