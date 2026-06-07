## ADDED Requirements

### Requirement: All 7 migrations apply cleanly
The system SHALL apply all Alembic migrations (001 through 007) to a fresh PostgreSQL database without errors.

#### Scenario: Fresh database migration
- **WHEN** `alembic upgrade head` is executed against an empty database
- **THEN** all 7 migrations complete without errors
- **THEN** the alembic_version table shows the head revision

#### Scenario: Required tables exist
- **WHEN** migrations complete successfully
- **THEN** the following tables exist: users, emotion_sessions, emotion_snapshots, emotion_analyses, scenarios, recommendations, recommendation_items, explainability_records, motivation_messages, ai_reasoning_traces, interaction_logs, user_behavior_state, identities, device_identities, runtime_sessions, safety_states, places, place_emotions

#### Scenario: Idempotent migration
- **WHEN** `alembic upgrade head` is executed a second time on the same database
- **THEN** it completes with no changes (already at head)
