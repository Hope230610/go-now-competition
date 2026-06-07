## ADDED Requirements

### Requirement: First-contact intervention policy
The system SHALL detect cold-start users (session_count <= 3 AND behavior_state is None) and apply a `first_contact` intervention policy that overrides normal policy selection. The `first_contact` policy SHALL select `gentle_push` with an empathy floor of 0.8 and exactly 1 recommendation, regardless of probability estimation.

#### Scenario: First session applies first-contact policy
- **WHEN** a user on their first session (session_count=1) submits an emotion analysis request and `behavior_state` is None
- **THEN** the PolicyEngine selects `first_contact` policy, and the InterventionDial produces an InterventionProfile with empathy=0.8, action=0.2, recommendation_count=1

#### Scenario: Second session still applies first-contact policy
- **WHEN** a user on their second session (session_count=2) has `behavior_state` still None (no feedback submitted)
- **THEN** the PolicyEngine selects `first_contact` policy

#### Scenario: Third session applies first-contact policy
- **WHEN** a user on their third session (session_count=3) has `behavior_state` still None
- **THEN** the PolicyEngine selects `first_contact` policy

#### Scenario: Fourth session reverts to normal policy
- **WHEN** a user on their fourth session (session_count=4) or later
- **THEN** the PolicyEngine applies normal policy selection (ignores first-contact override)

### Requirement: Cold-start trust building in recommendation card
The system SHALL modify the recommendation card style for cold-start sessions (session_count <= 3) to include an orientation explanation that describes why this specific recommendation was chosen, reducing the trust barrier for users with no behavioral history.

#### Scenario: Cold-start card shows reasoning
- **WHEN** a cold-start user receives a recommendation
- **THEN** the recommendation card includes an extra field `cold_start_note` with a brief explanation, such as "这是根据你现在的感受为你挑选的"

#### Scenario: Non-cold-start card omits reasoning
- **WHEN** a user with session_count > 3 receives a recommendation
- **THEN** the `cold_start_note` field is null and the card renders normally

### Requirement: Cold-start state defaults
The system SHALL return a `first_session` behavioral state for users on their first session (session_count=1) instead of the current default `resistant`, enabling differentiated first-session behavior without conflating cold-start with resistance.

#### Scenario: First session returns first_session state
- **WHEN** the BehaviorAggregator computes state for a user with session_count=1 and no behavioral history
- **THEN** the state is `first_session` (not `resistant`)

#### Scenario: Second session without feedback returns resistant
- **WHEN** the BehaviorAggregator computes state for a user with session_count=2 and no feedback submitted
- **THEN** the state is `resistant` (standard cold-start behavior)
