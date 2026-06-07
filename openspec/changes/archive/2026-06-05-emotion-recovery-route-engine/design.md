## Context

The `emotion-route-planner` change (2026-06-05) built a complete multi-stop route planning system: `RouteBuilder`, `RouteScorer`, `CandidateRetriever`, `ConstraintExtractor`, `EmotionNeedMapper`, and a full frontend with `RouteResult`, `RouteCard`, `RouteTimeline` components. The system works — it maps emotions to recovery sequences, retrieves POI candidates via `ScenePlaceMatcher`, composes 2-3 routes, and scores them across 7 dimensions.

However, the current implementation treats recovery as an implementation detail rather than the product's core value proposition. The emotion→need mapping uses loose strings (`"recover"`, `"release"`, `"stimulate"`). The UI says "为你规划了 3 条路线" and "查看详情". The scoring gives recovery_value only 0.10 weight — the same as novelty. The user's experience is "AI found me some places" rather than "AI understands my emotional state and is guiding me through recovery."

This change upgrades the route system from a place-optimizer to an emotional recovery engine without adding new AI pipeline steps or external dependencies.

## Goals / Non-Goals

**Goals:**
- Formalize `RecoveryGoal` as a typed enum replacing loose string-based needs
- Introduce `SceneProfile` with quantified emotion dimensions so scene selection is data-driven
- Promote `recovery_fit` to the dominant scoring dimension (0.30 weight)
- Generate per-step recovery narratives ("第一步：慢走15分钟，让身体放松下来")
- Reframe all UI copy around recovery paths instead of generic routes
- Add "生成恢复路线" CTA on the Result page as an alternative to "出发 →"

**Non-Goals:**
- New AI pipeline steps or LLM calls (Beta Freeze constraint)
- User preference learning or personalization
- Vector/embedding-based scene matching
- Route caching or Redis
- Multi-round planning or conversation
- New database tables or migrations

## Decisions

### Decision 1: RecoveryGoal as enum, not data model

**Choice**: Define `RecoveryGoal` as a Python enum in `backend/app/services/route_planner/recovery_goal.py` with a static mapping from emotion tags to goals.

**Alternatives considered**:
- Database-backed RecoveryGoal table — rejected: adds migration complexity, goals are stable and don't change at runtime
- Pydantic model with validation — rejected: enum is simpler, type-safe, and sufficient for a fixed set

**Rationale**: Recovery goals are a closed set (RESTORE_ENERGY, REDUCE_STIMULATION, LIGHT_SOCIAL, RELEASE_PRESSURE, SEEK_NOVELTY). They map 1:1 from the existing `RecoveryProfile.need` field. An enum gives type safety, IDE support, and testability without database overhead.

### Decision 2: SceneProfile as dataclass, not ORM model

**Choice**: Define `SceneProfile` as a frozen dataclass in `backend/app/services/route_planner/scene_profile.py` with 5 emotion dimension scores per scene type.

**Alternatives considered**:
- Extend existing `Scene` ORM model — rejected: would require migration, scene model is used by other systems
- YAML configuration file — considered viable but rejected for now: dataclass is easier to test and version-control alongside code

**Rationale**: Scene profiles are static reference data (scene types don't change at runtime). A frozen dataclass with a registry dict gives the same benefits as a database table without the migration cost. Can be migrated to YAML/DB later if scene count grows beyond 20.

### Decision 3: Wrapper pattern for RecoveryRouteGenerator

**Choice**: `RecoveryRouteGenerator` wraps existing `RouteBuilder` + `RouteScorer` rather than replacing them. It injects RecoveryGoal context and applies recovery-first scoring.

**Alternatives considered**:
- Modify `RouteBuilder` directly — rejected: breaks existing `/routes/plan` contract, violates Open/Closed principle
- New standalone generator — rejected: would duplicate candidate retrieval and composition logic

**Rationale**: The existing route planner works correctly. The wrapper adds recovery framing (goal, narrative, weight rebalance) without touching the composition logic. This preserves backward compatibility and allows gradual migration.

### Decision 4: Recovery narrative from templates, not LLM

**Choice**: Generate recovery narratives using Jinja2-style templates keyed on RecoveryGoal + route_style + stop sequence. Each template produces a step-by-step recovery description.

**Alternatives considered**:
- LLM-generated narrative — rejected: Beta Freeze prohibits new AI pipeline steps
- Hardcoded strings per emotion — rejected: doesn't compose well with variable stop counts

**Rationale**: Templates give deterministic, testable output. The narrative quality depends on template design, not model availability. 5 goals × 3 styles × variable stop counts = ~15 templates, manageable manually.

### Decision 5: Score weight rebalance via preset, not new dimensions

**Choice**: Add a `RECOVERY_FIRST` preset to `ScoringWeights` that sets recovery_value=0.30, emotion_fit=0.25, and reduces distance_cost/time_cost to 0.10 each. No new scoring dimensions.

**Rationale**: The existing 7 dimensions cover the recovery use case. The problem is weight allocation, not missing dimensions. A preset is a 3-line change vs. adding a new scorer.

## Risks / Trade-offs

**[Risk] SceneProfile data quality** → Mitigation: Start with manually curated profiles for 12 core scene types. Validate against existing emotion_scene_rule data. Add unit tests for profile-to-goal affinity scoring.

**[Risk] Template narrative feels mechanical** → Mitigation: Write templates with warm, conversational tone matching the project's AI voice guidelines. A/B test against current generic copy. Templates can be swapped to LLM generation later when Beta Freeze lifts.

**[Risk] Score weight change affects existing route ranking** → Mitigation: The recovery-first preset only applies when routes are generated through the new recovery route generator. Existing `/routes/plan` endpoint retains original weights.

**[Risk] Result page CTA adds navigation complexity** → Mitigation: "生成恢复路线" button navigates to `/routes` with recovery context in URL params. No new page — reuses existing RouteResult with recovery framing.
