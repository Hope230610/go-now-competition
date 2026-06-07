## ADDED Requirements

### Requirement: Top-K POI retrieval
The system SHALL retrieve the top K (default K=3) place candidates during Pipeline Step 2.95 POI Retrieval, ranked by the unified recommendation score. Each candidate SHALL include place metadata, recommendation score, score breakdown, and distance.

#### Scenario: Sufficient candidates available
- **WHEN** the POI retrieval step executes with K=3 and at least 3 candidates match the scene and location criteria
- **THEN** the system SHALL return exactly 3 candidates sorted by recommendation score descending

#### Scenario: Fewer than K candidates available
- **WHEN** the POI retrieval step executes and fewer than 3 candidates match
- **THEN** the system SHALL return all matching candidates (1 or 2) without padding with dummy entries

#### Scenario: No candidates available
- **WHEN** the POI retrieval step finds zero matching candidates
- **THEN** the system SHALL fall back to the existing single-recommendation path with `top_k_fallback: true`

### Requirement: Per-candidate recommendation expression
The system SHALL generate an independent recommendation expression (LLM-generated reason) for each of the Top-K candidates. Expressions SHALL be generated in a single batch call when possible, or sequentially with shared context.

#### Scenario: Batch expression generation
- **WHEN** Top-3 candidates are retrieved
- **THEN** the system SHALL invoke the expression LLM once with all 3 candidates in the prompt, requesting 3 distinct recommendation reasons, each referencing the specific place name and attributes

#### Scenario: Expression fallback
- **WHEN** the batch expression call fails or times out
- **THEN** the system SHALL generate expressions sequentially with individual timeouts, and if any individual call fails, use a template-based fallback reason

#### Scenario: Expression quality
- **WHEN** an expression is generated for a candidate
- **THEN** the expression SHALL reference the specific place name, at least one atmospheric attribute, and the user's emotional state, and SHALL NOT exceed 80 characters

### Requirement: Top-K response structure
The `AnalyzeResponse.recommendations` array SHALL contain up to 3 `RecommendationItem` entries, each with a `rank` field (1-based), the place info, recommendation reason, visual config, and score breakdown.

#### Scenario: Response with Top-3
- **WHEN** the pipeline produces 3 recommendations
- **THEN** the response SHALL include exactly 3 `RecommendationItem` objects with `rank` values of 1, 2, and 3

#### Scenario: Response backward compatibility
- **WHEN** the response contains fewer than 3 recommendations
- **THEN** existing frontend code that reads `recommendations[0]` SHALL continue to work without modification

### Requirement: User recommendation selection
The frontend Result page SHALL allow the user to select one of the Top-K recommendations as their preferred choice. Selection SHALL trigger a feedback event and update the action session state.

#### Scenario: User selects a recommendation
- **WHEN** the user taps the "depart" button on any of the Top-3 recommendation cards
- **THEN** the system SHALL: (1) mark that recommendation as `selected: true`, (2) mark other recommendations as `selected: false`, (3) submit selection feedback via the feedback API, and (4) create an action session for the selected place

#### Scenario: User browses without selecting
- **WHEN** the user scrolls through recommendations but does not tap any "depart" button
- **THEN** the system SHALL record a `dwell_time_ms` per card via implicit feedback, matching the existing dwell-time signal behavior

#### Scenario: Selection state persistence
- **WHEN** the user selects a recommendation and navigates to the map
- **THEN** the Zustand store SHALL persist the `selectedRecommendationIndex` so that navigating back to Result preserves the selection state

### Requirement: Top-K visual differentiation
The frontend SHALL visually distinguish the top-ranked recommendation from the others, indicating it as the AI's primary suggestion.

#### Scenario: Primary recommendation highlight
- **WHEN** the Result page renders Top-3 recommendations
- **THEN** the card with `rank: 1` SHALL have a distinct visual treatment (e.g., "AI 推荐" badge, larger card, or highlighted border) compared to cards with rank 2 and 3

#### Scenario: Ranking indicator
- **WHEN** each recommendation card renders
- **THEN** it SHALL display its rank number (1, 2, or 3) in a visible but non-intrusive location on the card
