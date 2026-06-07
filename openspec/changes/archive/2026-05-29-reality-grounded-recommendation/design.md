# Design: reality-grounded-recommendation

## Context

Go Now's recommendation pipeline has a critical product gap: it outputs abstract placeholder words ("想去的地方", "户外", "出门探索") instead of real place names. Root cause analysis identified three disconnected failure points:

1. **LLM expression prompt receives no POI data** — Step 3 in `ai_pipeline.py` sends only an archetype name (e.g., "安静咖啡馆") to the LLM. The prompt template in `prompt_compiler.py` asks for `"location_name": "地点类型"` (place type), so the LLM generates category-level words.

2. **Hardcoded fallback templates are abstract** — `fallback_manager.py` defines `_RECOMMENDATION_DEFAULTS` and `_ARCHETYPE_FALLBACK` with entries like `"location_name": "想去的地方"`.

3. **Place lookup is dead code** — `pipeline_adapter.py:520` reads `context.selected_archetype` which never exists (the actual attribute is `context.selected_candidates`). Even if it worked, only item 0 gets enriched.

Existing infrastructure that is currently disconnected from the pipeline:
- `AmapClient` — fully functional Gaode POI search client
- `nearby_search.py` — geo-query with emotion-weighted ranking
- `place_lookup.py` — archetype-to-emotion mapping (but never called)
- `PlaceEmotion` table — 15 seed places (Shanghai only)

**Constraint**: Architecture is FROZEN per Phase Policy. This design enriches the existing 4-step pipeline without adding new stages.

## Goals / Non-Goals

**Goals:**
- Every recommendation item MUST reference a real place name, real area, and real atmosphere
- The pipeline MUST retrieve real POI data before expression generation
- Intent understanding MUST decompose vague inputs ("想拍照") into spatial needs
- Fallbacks MUST use real city-level places, never abstract words
- The frontend MUST render real place images when available

**Non-Goals:**
- Multi-city seed data expansion beyond 4 cities (that's a separate data task)
- Real-time Amap photo retrieval for MVP (use curated image URLs)
- User-generated POI content system
- Multi-modal input (voice, image) intent parsing
- New pipeline stages — the 4-step architecture is frozen

## Decisions

### D1: Enrich Step 3 prompt with POI context (not add a new pipeline step)

**Decision**: Inject real POI data into the expression generation prompt at Step 3, rather than adding a new Step 2.5 or post-processing step.

**Why**: The architecture is frozen. Adding a new step violates the Phase Policy and requires changes to the governance layer. Enriching the existing Step 3 prompt is the minimal-change path: the LLM already generates descriptions — we just give it real place names to describe.

**Alternative considered**: Add a dedicated "POI Resolution" step between Step 2.7 (archetype selection) and Step 3 (expression). Rejected: violates frozen architecture, adds pipeline complexity, and the governance enforcement layer would need updating.

**How it works**:
1. After Step 2.7 selects the top archetype, a new `POIRetrievalService` is called with (archetype_id, user_location, emotion_context)
2. The service returns 2-3 real POI candidates per archetype
3. These are injected into the Step 3 prompt context alongside the archetype
4. The LLM receives: archetype + real place names + atmosphere + photo spots → generates grounded description

### D2: Two-tier POI retrieval (seed cache → Amap live search)

**Decision**: First query `PlaceEmotion` table for cached results. If fewer than 2 results, supplement with `AmapClient` live search.

**Why**: Seed data is instant (no API call) and has curated emotion tags. Amap provides breadth but has no emotion metadata. Using seed first minimizes API calls and latency.

**Tier structure**:
- **Tier 1 (seed)**: Query `PlaceEmotion` by archetype + emotion label + city. Returns places with pre-scored emotion weights.
- **Tier 2 (live)**: If Tier 1 returns < 2 results, call `AmapClient.search_poi()` with POI category derived from archetype, filtered by user location radius.
- **Tier 3 (city fallback)**: If both tiers return empty, use curated city-level fallback places (hardcoded list per city).

### D3: Hybrid intent understanding (rules + LLM)

**Decision**: Use rule-based keyword matching for common inputs, LLM decomposition for ambiguous inputs.

**Why**: Deterministic for common cases (fast, no API cost), flexible for edge cases.

**Rule layer** (examples):
- `拍照|摄影|出片` → `{intent: "photo", spatial_need: "scenic", atmosphere: ["aesthetic", "urban", "natural"]}`
- `累|疲惫|休息` → `{intent: "rest", spatial_need: "quiet", atmosphere: ["cozy", "indoor", "low_crowd"]}`
- `无聊|没事做` → `{intent: "explore", spatial_need: "varied", atmosphere: ["lively", "discovery"]}`

**LLM layer**: Triggered when no rule matches. Returns structured intent JSON with `confidence` field. If confidence < 0.6, falls back to archetype-only matching.

### D4: Fix attribute bug and extend enrichment to all items

**Decision**: Fix `pipeline_adapter.py:520` to read `context.selected_candidates[0]` instead of `context.selected_archetype`. Loop over all recommendation items for place enrichment.

**Why**: The current code is dead due to the attribute name bug. Fixing it + looping is the minimal code change.

**Implementation**:
```python
# Before (broken):
archetype_id = getattr(context, "selected_archetype", None)

# After (fixed):
candidates = getattr(context, "selected_candidates", [])
archetype_id = candidates[0] if candidates else None
```

### D5: Replace abstract fallback templates with POI-aware fallbacks

**Decision**: When LLM expression generation fails, instead of using abstract templates, the `FallbackManager` will:
1. Attempt POI retrieval for the selected archetype
2. If POI retrieval succeeds, use real place data in fallback template
3. If POI retrieval fails, use curated city-level fallback (e.g., "杭州·湖滨步行街")

**Why**: The current fallback path completely bypasses POI enrichment. Making the fallback itself POI-aware ensures that even failure paths produce real place names.

### D6: Real place images via EmotionSpacePortal adaptation

**Decision**: The frontend `EmotionSpacePortal` component will accept a `real_place_image_url` prop. When present, it uses the real place image as the base layer with emotion filters applied on top. When absent, it falls back to the current emotion-themed visual.

**Why**: Reuses the existing visual system (filters, overlays, grain) while grounding it in reality. No new component needed.

### D7: Location is optional request context, not identity state

**Decision**: User coordinates (`user_lat`, `user_lng`) are accepted as optional fields on `AnalyzeRequest`, used for this recommendation only, and are NOT persisted to user profile or behavioral context by default.

**Why**: This avoids privacy complexity and governance overhead in MVP. Coordinates are ephemeral — they flow through the pipeline to enable proximity-aware POI retrieval for a single request, then are discarded. No location history, no geo-profiling, no consent management beyond the browser's native geolocation permission.

**Implications**:
- `AnalyzeRequest` gains optional `user_lat: float | None`, `user_lng: float | None`, `user_city: str | None`
- `PipelineContext` gains `user_lat`, `user_lng`, `user_city` fields (request-scoped only)
- `POIRetrievalService.retrieve()` reads coordinates from `PipelineContext`
- If user denies geolocation, request proceeds without coordinates — city fallback or generic recommendation applies
- Future location-based personalization (geo-profiling, commute patterns) is a separate capability with its own consent model

**Frontend acquisition timing**: Geolocation is requested when the user clicks "tell me where to go" (on action, not on page load). This aligns the permission prompt with user intent, reducing perceived intrusiveness.

## Risks / Trade-offs

| Risk | Impact | Mitigation |
|------|--------|------------|
| Amap API rate limits during peak usage | Recommendation latency spikes | Two-tier retrieval: seed data first, Amap only for gaps. Cache Amap results 24h. |
| Seed data only covers 4 cities | Users outside those cities always hit Amap | Expand seed data to 4 cities for MVP; Amap provides global coverage as fallback. |
| LLM generates hallucinated place names | User searches for non-existent place | Validate LLM output against POI results; if mismatch, use the POI result's name directly. |
| Intent understanding misclassifies input | Wrong archetype selected | Intent is an additional signal, not a replacement for the existing emotion-archetype matching. Both signals are combined. |
| Architecture frozen constraint | Limits how much pipeline can change | All changes are within existing step boundaries (enrichment of Steps 2-3 context, not new steps). |

## Migration Plan

1. **Phase 1 (bug fix)**: Fix `selected_archetype` attribute bug in `pipeline_adapter.py`. This immediately enables existing (sparse) place lookup.
2. **Phase 2 (POI service)**: Implement `POIRetrievalService` with two-tier retrieval. Wire into pipeline after Step 2.7.
3. **Phase 3 (prompt enrichment)**: Update `prompt_compiler.py` to accept POI context. Update `_wrap_expression_llm` in `ai_pipeline.py`.
4. **Phase 4 (fallback reform)**: Replace abstract fallback templates in `fallback_manager.py`.
5. **Phase 5 (intent layer)**: Implement `SpatialIntentService` and integrate as additional signal for archetype selection.
6. **Phase 6 (frontend)**: Update `Result.tsx` to render real place images when available.

**Rollback**: Each phase is independently deployable. Phase 1 is a pure bug fix with zero risk. Phases 2-4 can be feature-flagged. Phase 5-6 are additive.

## Open Questions

- ~~**Amap API key availability**: Is the Amap API key provisioned and valid? Need to confirm before Phase 2.~~ **Resolved**: `AMAP_API_KEY` is configured in `backend/.env`. Tier 2 (Amap live search) is available. The empty-key guard (3A.8) remains as a defensive measure for environments without the key.
- **Image rights**: Can we use Amap place photos in the frontend? Need to check Amap ToS.
- **Seed data expansion scope**: How many cities to cover in MVP? Proposal says 4, but could start with 2 (Shanghai + user's current city).
