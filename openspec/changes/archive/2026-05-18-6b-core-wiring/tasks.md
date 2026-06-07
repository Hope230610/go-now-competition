# 6B-Core Wiring: Implementation Tasks

## Task 1: Wire EmotionSpaceMatcher into Pipeline
- [x] Add space matching step between CognitiveResolution and ConstraintGate
- [x] Feed CognitiveResolution output to EmotionSpaceMatcher
- [x] Store SpaceMatchingResult in PipelineContext
- [x] Verify: step is called and produces output

## Task 2: Enforce ConstraintGate (Hard Filter)
- [x] Change ConstraintGate from audit-only to hard filter
- [x] Ensure filtered candidates are stored in context
- [x] Remove invalid candidates from candidate pool
- [x] Verify: invalid candidates are eliminated

## Task 3: Implement Top-1 Archetype Selection
- [x] Select highest-scoring non-violated archetype
- [x] Store selected_archetype in PipelineContext
- [x] Apply INV-02: single decision constraint
- [x] Verify: exactly 1 archetype selected

## Task 4: Redesign Recommendation Step for Expression-Only
- [x] Modify execute_recommendation_step to receive selected archetype
- [x] Pass archetype + cognitive context to LLM (not full decision authority)
- [x] LLM generates title/description/reason based on archetype
- [x] Verify: LLM output matches archetype, doesn't choose alternative

## Task 5: Add Expression Generation Prompt
- [x] Create expression_generation prompt template
- [x] Input: archetype_id, archetype_name_zh, cognitive_resolution, constraints
- [x] Rules: DO NOT choose activity, DO NOT suggest alternatives, ONLY describe
- [x] Verify: prompt produces natural, low-pressure narration

## Task 6: Update PipelineContext and Response Assembly
- [x] Add selected_archetype field to PipelineContext
- [x] Update PipelineResult to include deterministic selection trace
- [x] Ensure AnalyzeResponse receives correct RecommendationOutput
- [x] Verify: response shape unchanged, internal logic different

## Task 7: Update Fallback Manager
- [x] Add deterministic fallback: top-1 archetype template
- [x] Fallback produces RecommendationOutput from archetype data
- [x] Verify: fallback path works without LLM

## Task 8: Write Tests for Determinism
- [x] Test: same input → same selected archetype (determinism)
- [x] Test: LLM output doesn't affect selection (isolation)
- [x] Test: invalid candidates eliminated (constraint enforcement)
- [x] Test: full pipeline trace complete (integration)
