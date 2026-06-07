# Proposal: reality-grounded-recommendation

## Why

The Recommendation Runtime outputs abstract placeholder words ("想去的地方", "户外", "出门探索") instead of real place names. This has three root causes: (1) the LLM expression generation prompt receives only archetype names with no real POI data, (2) hardcoded fallback templates use abstract words, and (3) the place lookup in `pipeline_adapter.py` has a bug (`context.selected_archetype` attribute never exists) so `find_place_for_archetype` is never called. The result is that Go Now behaves like a "mood chatbot" rather than a reality-grounded spatial recommendation product, directly violating the Reality Validation spec: users will not reach L1 (Recognized Self) if the system cannot name a real place.

## What Changes

- Add **intent understanding layer** between emotion analysis and scenario reasoning: decompose user input (e.g., "想拍照") into structured spatial intent (photo spots, atmosphere, night scenes) rather than mapping to generic archetypes.
- Add **nearby POI retrieval step** to the pipeline that queries real places from AmapClient + PlaceEmotion table, using user geolocation and emotion-archetype mapping.
- Fix the `selected_archetype` attribute bug in `pipeline_adapter.py` and extend place enrichment to all recommendation items (not just item 0).
- Replace all abstract fallback templates in `fallback_manager.py` with real-location-aware fallbacks that use nearest seed/Amap results.
- Update the expression generation prompt to inject real place context (name, address, atmosphere, photo spots) so the LLM generates grounded descriptions.
- Add **Recommendation Rendering spec** requiring every recommendation item to include a real place name, real area, atmosphere attributes, and emotion rationale.
- Add **Failure Governance** requiring structured fallback with real city-level or neighborhood-level places, never abstract words.

## Capabilities

### New Capabilities

- `spatial-intent-taxonomy`: Intent decomposition from user input into spatial-need categories (photo, escape, rest, explore, social, etc.) with LLM + rule hybrid.
- `nearby-poi-retrieval`: Pipeline-integrated POI retrieval combining AmapClient live search + PlaceEmotion seed data + geolocation, returning ranked real places per archetype.
- `recommendation-rendering`: Output contract requiring real place name, real area, atmosphere, emotion rationale, and motivation message per recommendation item.
- `failure-governance-recommendation`: Fallback strategy that uses city-level seed data or Amap category search when no exact match; never outputs abstract placeholder words.

### Modified Capabilities

- `place-data-system`: Add intent-to-POI-category mapping, expand seed data beyond Shanghai, add `photo_spots` and `atmosphere_summary` fields to Place model.
- `nearby-search-engine`: Add emotion-archetype-aware ranking that integrates with recommendation pipeline instead of being a separate endpoint.
- `recommendation-feedback`: Extend feedback to capture whether recommendation was "real-place-confirmed" vs "generic".
- `emotion-space-portal`: Require real place image URL from POI data; add image retrieval from Amap photo URLs or curated image sources.

## Impact

- **Pipeline core**: `ai_pipeline.py`, `pipeline_adapter.py`, `prompt_compiler.py`, `fallback_manager.py` — all require changes.
- **New services**: `spatial_intent_service.py`, `poi_retrieval_service.py` (replaces disconnected `place_lookup.py`).
- **Data model**: `Place` model needs `photo_urls`, `atmosphere_summary`, `poi_category` fields; seed data expansion to cover Beijing, Hangzhou, Shenzhen.
- **API contract**: `RecommendationItemOutput.location_name` becomes validated against real POI; new `place_id`, `atmosphere_attrs`, `image_url` fields.
- **Frontend**: `Result.tsx` must render real place images instead of abstract EmotionSpacePortal when real place data is available.
- **Governance**: Architecture frozen per Phase Policy; this change operates within existing pipeline boundary (4-step) and does not introduce new pipeline stages — it enriches Step 3 (expression generation) with POI context.
