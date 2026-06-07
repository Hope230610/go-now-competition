## ADDED Requirements

### Requirement: Concept-level learning from outcome patterns
The system SHALL analyze outcome patterns to discover new relationships not present in the current ontology. When a pattern of (emotion, space_type, outcome) consistently outperforms baseline by ≥0.15 over ≥200 sessions, it is flagged as a candidate concept.

#### Scenario: New emotion-space relationship discovered
- **WHEN** users with "boredom" (intensity 5-7) who visit botanical gardens show outcome improvement of +0.25 over baseline (200+ sessions)
- **THEN** the system proposes a new EmotionNeedEdge: boredom → "nature_seeking" (a need not currently in the taxonomy) and a new NeedSceneEdge: nature_seeking → botanical_garden

#### Scenario: Insufficient evidence
- **WHEN** a pattern shows high outcome improvement but only 50 sessions
- **THEN** the pattern is logged but not promoted; it awaits more data to reach the 200-session threshold

### Requirement: Ontology evolution proposal pipeline
When concept-level learning identifies a candidate new entity (sub-emotion, need, scene, atmosphere), it SHALL enter a formal proposal pipeline: observation → shadow → validation → promotion → (optional) core.

#### Scenario: New sub-emotion proposed
- **WHEN** the system discovers a distinct behavioral cluster around "creative restlessness" (high energy + high stimulation tolerance + preference for artistic spaces)
- **THEN** candidate sub_emotion "creative_restlessness" (parent: restlessness) enters observation phase with 90-day monitoring period

#### Scenario: Shadow period validates concept
- **WHEN** the candidate sub_emotion is used in shadow mode (influencing logs but not recommendations) and shows ≥0.10 improvement in recommendation relevance vs control
- **THEN** the candidate advances to validation phase

#### Scenario: Promotion to active ontology
- **WHEN** validation confirms the candidate with ≥0.15 improvement and ≥500 supporting sessions
- **THEN** the sub_emotion is promoted to the active ontology periphery (auto-approved, no human review needed for periphery additions)

#### Scenario: Core promotion requires human review
- **WHEN** a periphery entity has been active for ≥6 months with consistently high performance
- **THEN** it is proposed for core promotion but requires human review and approval before changing the stable taxonomy

### Requirement: Learning rate governance
Concept-level learning SHALL be rate-limited to prevent rapid ontology drift. Maximum: 2 new concepts promoted per ontology per quarter, and no concept can change the dominant classification of >10% of existing entities.

#### Scenario: Rate limit enforced
- **WHEN** 3 new sub-emotion candidates are validated in Q1
- **THEN** only the top 2 (by outcome improvement) are promoted; the third waits for Q2

#### Scenario: Drift limit enforced
- **WHEN** promoting a new scene would change the dominant classification of 15% of existing places
- **THEN** the promotion is paused and flagged for human review

### Requirement: Learning signal contract
All concept-level learning signals SHALL follow a defined contract: signal_type (discovery/evolution/deprecation), source (outcome_analysis/clustering/feedback), confidence, supporting_evidence_count, observation_period_days, and proposed_change_description.

#### Scenario: Signal emitted for new concept
- **WHEN** the system discovers a new compound need
- **THEN** a learning signal is emitted with: signal_type=discovery, source=outcome_analysis, confidence=0.72, evidence_count=250, observation_days=45, description="compound_need: recovery+connection with positive outcomes in quiet social spaces"

#### Scenario: Signal consumed by governance
- **WHEN** a learning signal is emitted
- **THEN** the governance subsystem validates it against rate limits and drift bounds before allowing promotion

### Requirement: Reversibility of learned concepts
Any concept promoted through learning SHALL be reversible. If a promoted concept's outcome quality drops below baseline for ≥30 consecutive days, it is automatically demoted back to observation.

#### Scenario: Auto-demotion on quality drop
- **WHEN** sub_emotion "creative_restlessness" (promoted 3 months ago) shows outcome quality below baseline for 35 days
- **THEN** the sub_emotion is demoted to observation status and its influence on recommendations is removed

#### Scenario: Quality recovery prevents demotion
- **WHEN** a concept's outcome quality drops below baseline for 20 days then recovers
- **THEN** the demotion counter resets; no action is taken
