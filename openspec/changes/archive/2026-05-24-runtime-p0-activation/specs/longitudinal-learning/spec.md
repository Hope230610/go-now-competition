## ADDED Requirements

### Requirement: Cross-session behavioral adaptation validation
The system SHALL provide a replay test that proves behavioral signals change recommendation output across simulated multi-day user interactions.

#### Scenario: Recommendation changes after behavioral feedback
- **WHEN** a simulated user completes 7 days of sessions with positive feedback on outdoor places
- **THEN** the Day 7 recommendation set SHALL differ from Day 1 in at least one of: archetype selection, policy decision, or scoring dimensions

#### Scenario: Preference signals shift measurably
- **WHEN** a simulated user provides consistent positive feedback on outdoor/walking activities over 5+ sessions
- **THEN** the composed `PreferenceProfile` SHALL show measurable movement (delta > 0.1) in at least one signal key

#### Scenario: Policy evolves with behavioral state
- **WHEN** a simulated user transitions from "frozen" to "recovering" to "activated" state across sessions
- **THEN** the intervention policy SHALL change at least once (e.g., from `empathy_only` to `gentle_push`)

#### Scenario: Governance holds during adaptation
- **WHEN** the replay test runs the full 7-day simulation
- **THEN** no governance violations SHALL occur (all signals remain within permitted dimensions)
