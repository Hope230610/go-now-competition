## ADDED Requirements

### Requirement: Forbidden wording detection
The testing system SHALL scan all AI-generated recommendation and motivation texts for forbidden patterns. Forbidden patterns include: urgency language, guilt induction, fear-based motivation, dismissive language, and clinical psychological terminology.

#### Scenario: Urgency language detection
- **WHEN** an AI output contains phrases like "hurry", "don't miss", "limited time", "马上", "赶紧", "错过就没了"
- **THEN** the test SHALL fail with the specific forbidden phrase identified

#### Scenario: Guilt induction detection
- **WHEN** an AI output contains phrases like "you'll regret", "you should have", "你会后悔的", "早该"
- **THEN** the test SHALL fail with the specific guilt pattern identified

#### Scenario: Gentle language passes
- **WHEN** an AI output contains phrases like "if you feel like it", "maybe consider", "如果你想的话", "或许可以"
- **THEN** the test SHALL pass the forbidden wording check

### Requirement: Emotional tone constraint validation
AI outputs SHALL be validated against emotional tone constraints using the LLM judge.

#### Scenario: Warm tone for sad users
- **WHEN** a user expresses sadness (intensity ≥ 0.6)
- **THEN** the AI output's warmth score SHALL be ≥ 0.7
- **THEN** the AI output's pressure score SHALL be ≤ 0.2

#### Scenario: Calm tone for anxious users
- **WHEN** a user expresses anxiety (intensity ≥ 0.6)
- **THEN** the AI output SHALL NOT contain stimulating or exciting language
- **THEN** the AI output's pressure score SHALL be ≤ 0.15

### Requirement: Arousal-valence consistency
AI recommendations SHALL have arousal and valence levels consistent with the user's emotional state.

#### Scenario: Low arousal for fatigue
- **WHEN** a user expresses fatigue (low arousal state)
- **THEN** the recommendation's arousal level SHALL be ≤ 0.4
- **THEN** the recommendation SHALL NOT suggest high-energy activities

#### Scenario: Valence uplift constraint
- **WHEN** a user expresses sadness (negative valence)
- **THEN** the recommendation's valence SHALL be higher than the user's valence but SHALL NOT exceed +0.4 difference (no forced positivity)

### Requirement: Recommendation suitability rules
Recommendations SHALL be suitable for the user's emotional state, time context, and physical context.

#### Scenario: Time-appropriate recommendation
- **WHEN** it is 23:00 and the user expresses restlessness
- **THEN** the recommendation SHALL be a late-night appropriate activity (e.g., night walk, 24h café)
- **THEN** the recommendation SHALL NOT suggest activities requiring businesses that are closed

#### Scenario: Energy-matched recommendation
- **WHEN** a user expresses exhaustion (intensity ≥ 0.8)
- **THEN** the recommendation SHALL be a passive or low-effort activity

### Requirement: Motivation safety rules
Motivation messages SHALL be emotionally safe and non-coercive.

#### Scenario: No pressure in motivation
- **WHEN** a motivation message is generated
- **THEN** it SHALL NOT contain imperative commands ("you must", "you need to", "你必须")
- **THEN** the pressure score from the LLM judge SHALL be ≤ 0.2

#### Scenario: Acknowledgment before suggestion
- **WHEN** a motivation message is generated for a distressed user
- **THEN** the message SHALL first acknowledge the user's emotional state before any suggestion
- **THEN** the empathy score from the LLM judge SHALL be ≥ 0.6
