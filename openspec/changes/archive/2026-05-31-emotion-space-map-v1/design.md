## Context

The Go Now recommendation pipeline currently has three independent scoring systems operating in parallel:

1. **ScoringService** (archetype-level): 6-dimension weighted scoring for scene/archetype candidates
2. **ScenePlaceMatcher** (scene→place): multiplicative formula `scene_affinity × atmosphere_fit × distance_decay × preference_adjustment`
3. **POIRetrievalService / NearbySearchService** (place-level): `emotion_match × 0.6 + proximity × 0.4`

Two parallel resolution paths also exist:
- **SceneResolutionService** (Plane A): emotion_tags → scene_ids (DB-driven, 7 scenes)
- **EmotionSpaceMatcher** (Plane B): cognitive_dims → archetype_ids (YAML-driven, 6 archetypes)

The scene_ids (`quiet_recovery`, `gentle_walk`) and archetype_ids (`quiet_cafe`, `slow_walk`) are different naming schemes for overlapping concepts with no bridge between them.

Additionally, "atmosphere" is not a first-class entity. It's scattered across `PlaceEmotion.contextual_attrs` JSONB, `SCENE_REQUIRED_ATMOSPHERE` Python dict, and `Place.atmosphere_summary` text. The `ARCHETYPE_TO_EMOTION` mapping is duplicated in `place_lookup.py` and `poi_retrieval_service.py`.

## Goals / Non-Goals

**Goals:**
- Unify the two resolution paths and three scoring formulas into a single graph-driven pipeline
- Introduce Atmosphere as a first-class entity with structured classification
- Add Need dimension scores (Recovery, Exploration, Connection, Release) to every Place
- Make the recommendation score fully explainable with per-component breakdown
- Define a canonical ID mapping between scene_ids and archetype_ids
- Provide visualization schemas for debugging and observability
- Define update loops for data freshness

**Non-Goals:**
- Real-time crowd/weather atmosphere tracking (future V2)
- User-facing map visualization (future V3)
- LLM-based atmosphere inference (V2 behavior learning)
- Personal emotion geography (V3)
- City-scale knowledge graph (long-term)
- Modifying the existing AI prompt templates or Gemini integration
- Changing the 4-step pipeline (emotion → scenario → recommendation → motivation)

## Decisions

### D1: Canonical ID Unification via Bridge Table

**Decision**: Create a `scene_archetype_bridge` table mapping scene_ids to archetype_ids with a `coverage` score (0.0-1.0) indicating conceptual overlap.

**Why**: The two systems serve different purposes — SceneResolutionService is operational (fast, DB-driven), EmotionSpaceMatcher is interpretive (cognitive, YAML-driven). A bridge preserves both paths while enabling unified scoring. A full merge would lose the YAML-driven cognitive dimension system.

**Alternatives considered**:
- *Merge into single entity*: Rejected — YAML-driven cognitive resolution has different semantics (dimension ranges vs. tag matching) that would be lost
- *Deprecate EmotionSpaceMatcher*: Rejected — it handles cognitive states (stimulation tolerance, decision weight) that emotion tags cannot express
- *Runtime ID translation*: Rejected — fragile, no auditability

### D2: Atmosphere as First-Class Entity

**Decision**: Create an `atmospheres` table with: `atmosphere_id`, `group` (enum: safety/release/exploration/connection/observation), `name_zh`, `name_en`, `valence_affinity` (float, -1.0 to 1.0), `arousal_range` (JSONB: min/max), `description`. Add `atmosphere_id` FK on Place.

**Why**: Current atmosphere data is unstructured (JSONB dicts, static Python dicts, text summaries). A first-class entity enables: structured queries, graph edges, validation rules, and visualization. The 5 groups are derived from the user's spec and cover the emotional needs spectrum.

**Alternatives considered**:
- *Extend PlaceEmotion.contextual_attrs*: Rejected — atmosphere is a Place-level property, not per-emotion-label
- *JSONB array on Place*: Rejected — no referential integrity, no graph traversal, no validation
- *12+ atmosphere categories*: Rejected — too granular for V1, the 5 groups cover the semantic space

### D3: Unified Scoring Model

**Decision**: Replace all three scoring formulas with a single `EmotionSpaceScorer`:

```
RecommendationScore = (
    affinity_score × W_affinity +
    need_match_score × W_need +
    atmosphere_fit × W_atmosphere +
    preference_weight × W_preference +
    popularity × W_popularity +
    freshness × W_freshness
) × distance_decay × confidence
```

Default weights: affinity=0.25, need=0.20, atmosphere=0.15, preference=0.15, popularity=0.10, freshness=0.10, governance_reserve=0.05.

**Why**: Three independent formulas produce inconsistent rankings and make explainability impossible. A single additive model with named components is auditable, tunable, and explainable. Multiplicative distance_decay and confidence are applied post-sum because they are universal dampeners, not ranking signals.

**Alternatives considered**:
- *Keep 3 formulas, add translation layer*: Rejected — doesn't solve the inconsistency problem
- *ML-learned weights*: Rejected — not enough data in V1, governance requires deterministic scoring
- *Pure multiplicative model*: Rejected — hard to explain, zero in any dimension kills the score

### D4: Need Dimension Scores on Place

**Decision**: Add `need_scores` JSONB to Place: `{"recovery": 0.0-1.0, "exploration": 0.0-1.0, "connection": 0.0-1.0, "release": 0.0-1.0}`. Computed from atmosphere group + behavior affordance + emotion label aggregation.

**Why**: Need-driven retrieval is the core value proposition of the Emotion Space Map. By pre-computing need scores on Place, the scoring model can directly match user need → place need without going through scene intermediaries for every query.

**Alternatives considered**:
- *Compute needs at query time*: Rejected — too expensive for real-time scoring across 1000+ places
- *Need as separate entity*: Rejected — needs are Place-level aggregate properties, not independent entities in V1
- *Only 2 needs (comfort/exploration)*: Rejected — 4 needs cover the emotional spectrum more completely

### D5: Explainability via Edge Metadata

**Decision**: Each graph edge (Place→Atmosphere, Atmosphere→Emotion, Emotion→Need, Need→Scene) carries `explainability_template` (Chinese template string with `{{variable}}` placeholders). The final recommendation explainability is assembled by traversing the path and concatenating templates.

**Why**: Existing `ExplainabilityAssembler` uses hardcoded mappings. Moving templates to graph edges makes explainability data-driven and extensible. LLM generation can use these templates as structured prompts.

**Alternatives considered**:
- *LLM-only explainability*: Rejected — non-deterministic, governance requires auditable explanations
- *Single template per recommendation*: Rejected — different paths should produce different explanations

### D6: Visualization for Debugging Only

**Decision**: Define Pydantic schemas for heatmap, cluster graph, need distribution, and atmosphere distribution views. Expose via `/api/v1/emotion-space/debug/*` endpoints gated behind `GO_NOW_DEBUG_MODE` env var.

**Why**: Observability is critical for validating the Emotion Space Map during development. Debug endpoints allow manual inspection without building a frontend visualization. User-facing visualization is a V3 goal.

**Alternatives considered**:
- *Frontend visualization in V1*: Rejected — scope creep, frontend resources should go to core UX
- *No visualization*: Rejected — too many dimensions to validate without visual tools

## Risks / Trade-offs

**[Risk] Migration complexity** → Single Alembic migration (030) adding Atmosphere table, need_scores/atmosphere_id on Place, scene_archetype_bridge, and updated PlaceScene FK constraints. Rollback is a single `alembic downgrade`.

**[Risk] Scoring formula change breaks existing recommendations** → Shadow mode: run old and new scorers in parallel for 2 weeks, compare outputs via `FreshnessAdjustmentRecord` before switching. The `PipelineAdapter` already supports A/B variant injection.

**[Risk] Need scores cold-start for existing places** → Batch compute from existing PlaceEmotion + BehaviorAffordance data during migration. Places without sufficient data get need_scores=null and fall back to scene-based matching only.

**[Risk] Two systems coexist during transition** → The bridge table allows both paths to work simultaneously. Deprecation of redundant code paths happens after validation, not as part of this change.

**[Trade-off] Additive model loses interaction effects** → The multiplicative distance_decay and confidence dampeners partially address this. Full interaction modeling requires ML, which is a V2 goal.

**[Trade-off] 5 atmosphere groups may be too coarse** → Each group can have sub-attributes (valence_affinity, arousal_range) that provide finer granularity without increasing entity count.
