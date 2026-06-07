## Context

The Go Now Route Planning system has two pipeline versions (V1 and V2) with all components built, but V2 is effectively broken. A full audit revealed:

1. **ConstraintSolver** crashes every V2 request due to `budget_level` str-vs-int type mismatch, silently falling back to V1
2. **CandidateRetriever** has dead filters — business hours never called, price/weather filters read keys that `ScenePlaceMatcher` never populates
3. **Frontend** has 6 `any` casts in route components and missing type fields causing silent data loss
4. **Navigation flow** requires going through Result page before reaching RouteResult

The Beta Freeze is active — only bug fixes, performance, UX polish, and data improvements are allowed. No new features, architectures, or dependencies.

## Goals / Non-Goals

**Goals:**
- V2 ConstraintSolver processes budget_level correctly (string→int normalization)
- V2 constraint relaxation doesn't crash on queue_tolerance
- Business hours filter is wired into CandidateRetriever pipeline
- Price and weather filters actually take effect (score_breakdown keys populated)
- RouteOptimizer never propagates unhandled exceptions
- Frontend route types are fully synced with backend schemas
- All `any` casts in route components are eliminated
- Home → Analysis → RouteResult flow works without intermediate Result page

**Non-Goals:**
- No new features, agents, or pipelines
- No database schema changes
- No new external dependencies
- No Redis migration for in-memory cache
- No route event tracking additions (out of scope for stabilization)

## Decisions

### D1: BudgetNormalizer at schema boundary

**Decision**: Create a `_normalize_budget_level()` helper in `solver.py` that maps "low"→1, "medium"→2, "high"→3. Apply it at the entry of `_evaluate_budget()` and in constraint relaxation.

**Rationale**: The schema defines `budget_level` as str throughout the pipeline (ConstraintSet, RoutePlanRequest). Changing the schema to int would be a breaking API change. Normalizing at the solver boundary is minimal-impact.

**Alternatives considered**:
- Change ConstraintSet.budget_level to int → rejected: breaking API change, violates Beta Freeze
- Add a Pydantic validator on ConstraintSet → rejected: would change serialized output, potential downstream breakage

### D2: QueueTolerance enum extension

**Decision**: Add `"high"` to the `QueueTolerance` enum (currently: none, low, moderate).

**Rationale**: The relaxation logic needs to set queue_tolerance to "high" when fully relaxed. The enum is internal-only (not exposed in API), so adding a value is safe.

**Alternatives considered**:
- Cap relaxation at "moderate" → rejected: loses expressiveness for extreme relaxation
- Use raw string instead of enum → rejected: loses type safety

### D3: Score breakdown population in ScenePlaceMatcher

**Decision**: Add `price_level` and `weather_suitability` keys to `score_breakdown` dict in `ScenePlaceMatcher.match()`. Pull price_level from `place.price_tier` (already on UnifiedPOI). Pull weather_suitability from a simple mapping based on `place.indoor_outdoor` tag.

**Rationale**: These fields exist on the POI data model but aren't surfaced in score_breakdown. The filters in CandidateRetriever already read them — they just need the data populated.

**Alternatives considered**:
- Remove the dead filters → rejected: the filters are correct logic, just missing data
- Compute weather_suitability from real weather API → rejected: out of scope for stabilization

### D4: Exception guard at RouteOptimizer level

**Decision**: Add try/except in `RouteOptimizer.optimize()` that catches all exceptions and returns empty list (matching the contract `generate_v2` already expects).

**Rationale**: Currently the optimizer has no error handling — exceptions propagate to the broad catch in `generate_v2`. Adding a targeted catch at the optimizer level provides better logging and faster fallback.

**Alternatives considered**:
- Leave as-is (rely on generate_v2 catch) → rejected: no logging at failure point, harder to diagnose
- Add per-step try/except → rejected: over-engineered for stabilization

### D5: Frontend type additions (additive only)

**Decision**: Add missing fields to frontend types (`departure_probability`, `history_affinity`, `budget_level`, `departure_time`, `weather`) as optional properties. Remove `any` casts by using these typed fields.

**Rationale**: All additions are optional fields — existing code that doesn't use them won't break. The `any` casts exist specifically because these fields are missing.

## Risks / Trade-offs

- **[Risk] Price/weather normalization is simplistic** → Mitigation: Use basic indoor/outdoor mapping for weather; price_tier is already structured data. Acceptable for demo quality.
- **[Risk] Business hours filter may over-filter POIs with incomplete data** → Mitigation: Default to "open" when operating hours data is missing (permissive default).
- **[Risk] Adding "high" to QueueTolerance enum affects validation** → Mitigation: Only used in internal relaxation logic, not in API request validation.
