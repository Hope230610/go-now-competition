## ADDED Requirements

### Requirement: Explainability contract per recommendation
Each recommendation item returned in `AnalyzeResponse` SHALL include an `explainability` object containing: `psychological_need` (what the user needs right now), `behavior_goal` (what behavioral change this supports), `why_this_scene` (why this specific place matches), `why_low_pressure` (why this won't overwhelm the user), and `expected_emotional_shift` (projected emotional transition).

#### Scenario: Full explainability present
- **WHEN** the pipeline completes a recommendation with sufficient cognitive and scoring data
- **THEN** each recommendation item in the response SHALL include all five explainability fields as non-empty strings

#### Scenario: Insufficient data gracefully degrades
- **WHEN** the pipeline completes a recommendation but cognitive resolution data is missing (e.g., fallback path)
- **THEN** the explainability fields SHALL be populated with "I recommended this based on your current mood" as a single fallback sentence, and the structured fields SHALL be null

### Requirement: Explainability assembled from pipeline computation
The `ExplainabilityAssembler` SHALL construct explainability fields by reading existing pipeline outputs: `CognitiveResolution` (for psychological_need, behavior_goal), `SpaceMatchingOutput` (for why_this_scene), `ConstraintGate` results (for why_low_pressure), and `EmotionAnalysisOutput` (for expected_emotional_shift). No additional LLM calls SHALL be made for explainability generation.

#### Scenario: Assembler reads cognitive resolution
- **WHEN** the pipeline has completed cognitive resolution for a session
- **THEN** the assembler SHALL map `CognitiveResolution.psychological_need` to `explainability.psychological_need` and `CognitiveResolution.behavior_tendency` to `explainability.behavior_goal`

#### Scenario: Assembler reads space matching
- **WHEN** the pipeline has matched archetypes to space requirements
- **THEN** the assembler SHALL construct `explainability.why_this_scene` from the top-scoring archetype's dimension match details

#### Scenario: Assembler reads constraint gate
- **WHEN** the constraint gate has filtered or warned on candidates
- **THEN** the assembler SHALL construct `explainability.why_low_pressure` from the constraint gate's soft-constraint reasoning (e.g., "this is within walking distance" or "this is a quiet space")

### Requirement: Explainability persisted to database
The system SHALL persist explainability data to the `explainability_records` table for each recommendation item. The `ExplainabilityRecord` SHALL be created in the same transaction as the `RecommendationItem`.

#### Scenario: Explainability saved with recommendation
- **WHEN** a `RecommendationItem` is persisted after pipeline completion
- **THEN** an `ExplainabilityRecord` SHALL be created with `recommendation_item_id` pointing to the new item, and fields `emotion_reasoning`, `emotion_match_detail` populated from the assembler output

#### Scenario: Explainability is immutable after creation
- **WHEN** an `ExplainabilityRecord` has been persisted
- **THEN** subsequent operations SHALL NOT modify it (the model extends `ImmutableMixin`)

### Requirement: Explainability in API response schema
The `RecommendationItemResponse` schema SHALL include an optional `explainability` field of type `ExplainabilityResponse`. This field SHALL be populated when `ExplainabilityRecord` exists for the item.

#### Scenario: Response includes explainability
- **WHEN** the API returns a recommendation that has an `ExplainabilityRecord`
- **THEN** the `recommendation_item.explainability` field SHALL contain the five structured fields

#### Scenario: Response omits explainability when absent
- **WHEN** the API returns a recommendation without an `ExplainabilityRecord` (legacy or fallback)
- **THEN** the `recommendation_item.explainability` field SHALL be null

### Requirement: Explainability field coverage target
At least 90% of non-fallback recommendations SHALL have complete explainability records within 30 days of deployment. Coverage is measured as `count(recommendations with explainability) / count(all non-fallback recommendations)`.

#### Scenario: Coverage measurement
- **WHEN** a weekly coverage report is generated
- **THEN** the system SHALL compute and log the explainability coverage ratio

#### Scenario: Coverage below threshold triggers alert
- **WHEN** coverage drops below 90%
- **THEN** the system SHALL log a governance warning (not a hard failure, as cold-start and fallback cases are expected)
