## ADDED Requirements

### Requirement: Intent decomposition from user input
The system SHALL decompose user free-text input into a structured `SpatialIntent` object containing: `primary_intent` (enum), `spatial_need` (enum), `atmosphere_tags` (list of strings), and `confidence` (float 0-1). This decomposition SHALL happen between emotion analysis (Step 1) and archetype selection (Step 2.7) as an additional signal.

#### Scenario: Photo-related input decomposed correctly
- **WHEN** user input is "想拍照"
- **THEN** SpatialIntent has `primary_intent: "photo"`, `spatial_need: "scenic"`, `atmosphere_tags: ["aesthetic", "urban", "natural"]`, `confidence >= 0.8`

#### Scenario: Rest-related input decomposed correctly
- **WHEN** user input is "好累，想找个安静的地方待着"
- **THEN** SpatialIntent has `primary_intent: "rest"`, `spatial_need: "quiet"`, `atmosphere_tags: ["cozy", "indoor", "low_crowd"]`, `confidence >= 0.8`

#### Scenario: Ambiguous input triggers LLM decomposition
- **WHEN** user input is "不知道干嘛" and no rule matches
- **THEN** the system invokes LLM intent decomposition and returns SpatialIntent with `confidence` reflecting the LLM's certainty

#### Scenario: Low-confidence intent falls back gracefully
- **WHEN** LLM returns SpatialIntent with `confidence < 0.6`
- **THEN** the system ignores the intent signal and relies solely on the existing emotion-archetype matching for archetype selection

### Requirement: Spatial intent taxonomy
The system SHALL support the following `primary_intent` enum values: `photo`, `rest`, `explore`, `social`, `escape`, `food`, `exercise`, `culture`, `romantic`, `solitude`. Each intent SHALL map to a set of POI categories for retrieval.

#### Scenario: Intent-to-POI-category mapping exists for all intents
- **WHEN** any valid `primary_intent` is selected
- **THEN** there exists at least one POI category mapping for that intent in the `INTENT_TO_POI_CATEGORY` configuration

#### Scenario: Photo intent maps to scenic POI categories
- **WHEN** `primary_intent` is `"photo"`
- **THEN** mapped POI categories include at least `["风景名胜", "公园广场", "文化创意园"]`

### Requirement: Rule-based keyword matching layer
The system SHALL first attempt rule-based matching using a keyword table (`INTENT_KEYWORD_RULES`) before invoking LLM. Rules SHALL match keywords in the user input (case-insensitive, Chinese-aware) and return the corresponding SpatialIntent directly.

#### Scenario: Common photo keyword matched by rule
- **WHEN** user input contains "拍照" or "摄影" or "出片"
- **THEN** the rule layer returns `SpatialIntent(primary_intent="photo", spatial_need="scenic", confidence=0.9)` without calling LLM

#### Scenario: No keyword match triggers LLM fallback
- **WHEN** user input is "心情复杂" and no keyword rule matches
- **THEN** the system calls the LLM intent decomposition endpoint

### Requirement: Intent signal integration with archetype selection
The `SpatialIntent` SHALL be passed as an additional scoring signal to the archetype selection step (Step 2.7). Archetypes whose spatial_need matches the intent's spatial_need SHALL receive a scoring boost of +0.1 to their composite score.

#### Scenario: Intent boosts matching archetype
- **WHEN** SpatialIntent has `spatial_need: "quiet"` and archetype "quiet_cafe" has spatial_need "quiet"
- **THEN** "quiet_cafe" archetype receives a +0.1 score boost in Step 2.7

#### Scenario: Intent does not penalize non-matching archetypes
- **WHEN** SpatialIntent has `spatial_need: "scenic"` and archetype "quiet_cafe" has spatial_need "quiet"
- **THEN** "quiet_cafe" archetype score is unchanged (no penalty)
