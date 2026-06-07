## 1. Backend: VisualConfig Schema

- [x] 1.1 Create `backend/app/schemas/visual_config.py` with `VisualConfig` Pydantic model — fields: `image_url`, `filter_intensity` (0.0-0.6), `color_temperature` (0.0-1.0), `saturation` (0.6-1.2), `blur_radius` (0.0-4.0), `brightness` (0.8-1.2), `contrast` (0.8-1.1), `overlay_colors` (list[str]), `overlay_opacity` (0.1-0.4), `grain_intensity` (0.0-0.3), `use_gradient_fallback` (bool). All float fields use `Field(ge=..., le=...)` validation per project pattern. **Governance:** Schema only, no boundary impact.

- [x] 1.2 Add `visual: VisualConfig | None = None` field to `RecommendationItemResponse` in `backend/app/schemas/session.py`. Ensure backwards-compatible serialization (extra field ignored by old consumers). **Governance:** Response schema extension, no runtime boundary change.

## 2. Backend: EmotionVisualMapper Service

- [x] 2.1 Create `backend/app/services/emotion_visual_mapper.py` — stateless pure-function module (following `policy_engine.py` pattern). Implement `map_emotion_to_visual(primary_emotion, valence, arousal, intensity, scenario_type, place_type) -> VisualConfig`. **Governance:** New service within Emotion Runtime boundary.

- [x] 2.2 Create `backend/app/services/visual_mapping_registry.py` — registry module containing: (a) emotion-to-mood-category mapping (7 canonical emotions → mood categories), (b) mood-category-to-overlay-colors mapping (from EmotionLegend color system), (c) place-type-to-image-index mapping for curated library, (d) default fallback values. **Governance:** Static config, no boundary impact.

- [x] 2.3 Implement filter parameter derivation logic: valence → color_temperature (negative=warm), arousal → blur + contrast (low=soft, high=sharp), intensity → filter_intensity with logarithmic ceiling at 0.6, place_type → saturation + brightness. Per spec: EmotionVisualMapper SHALL derive visual parameters from emotion dimensions. **Governance:** Pure computation, no boundary impact.

- [x] 2.4 Implement deterministic image selection: `(place_type, mood_category)` → hash → fixed index into curated image list. Include 3-tier fallback: (1) `(place_type, mood)`, (2) `(place_type, "neutral")`, (3) `default_gradient` with `use_gradient_fallback=true`. Log fallback via structlog. **Governance:** No boundary impact.

- [x] 2.5 Integrate EmotionVisualMapper into the recommendation pipeline — after recommendation items are generated, call `map_emotion_to_visual()` for each item and populate the `visual` field. Skip in `fallback`/`degraded` runtime mode (set `visual=None`). **Governance:** Pipeline enhancement within existing Emotion Runtime boundary.

## 3. Backend: Unit Tests

- [x] 3.1 Create `backend/tests/unit/test_emotion_visual_mapper.py` — test all 7 emotion categories produce valid VisualConfig, test filter_intensity ceiling (intensity=1.0 → ≤0.6), test deterministic selection (same inputs → same image_url), test fallback chain for unknown place_type, test degraded mode returns None. **Governance:** Test-only, no boundary impact.

## 4. Frontend: VisualConfig Types & Image Library

- [x] 4.1 Create `go_now_frontend/src/types/visualConfig.ts` — TypeScript interface `VisualConfig` matching the backend Pydantic schema. Add `visual?: VisualConfig | null` to the `RecommendationItem` interface in `apiService.ts`. **Governance:** Type extension, no boundary impact.

- [x] 4.2 Create `go_now_frontend/public/images/emotion-spaces/` directory structure — organize by `(place_type, mood_category)` naming convention. Prepare placeholder images (minimum: 5 place types × 3 moods = 15 images for MVP). Source images from Unsplash (free commercial license) or generate with AI. Target: 100-200KB per image, WebP preferred, JPEG fallback. **Governance:** Static assets, no boundary impact.

## 5. Frontend: EmotionSpacePortal Component

- [x] 5.1 Create `go_now_frontend/src/components/EmotionSpacePortal.tsx` — multi-layer rendering component. Base layer: `<img>` with CSS filter string composed from VisualConfig fields. Overlay layer: `::after` pseudo-element with `linear-gradient` from `overlay_colors`. Grain texture layer: CSS noise pattern with `grain_intensity`. **Governance:** UI component, no boundary impact.

- [x] 5.2 Implement CSS filter composition utility in `go_now_frontend/src/utils/emotionVisual.ts` — function `buildFilterString(config: VisualConfig): string` that combines blur, brightness, contrast, saturate, sepia, hue-rotate into a single CSS filter property. Map `color_temperature` to sepia + hue-rotate values. **Governance:** Utility, no boundary impact.

- [x] 5.3 Implement loading states and fallback: (a) loading — solid background from first overlay color with pulse animation, (b) loaded — 300ms fade-in via Framer Motion, (c) error — gradient-only fallback with elevated overlay opacity (0.5). **Governance:** UI behavior, no boundary impact.

- [x] 5.4 Implement cross-card visual transitions: use Framer Motion `AnimatePresence` with `exitBeforeEnter` for image cross-fade, CSS `transition: all 400ms ease-out` for filter/overlay parameter changes. Handle rapid switching without accumulation. **Governance:** UI animation, no boundary impact.

- [x] 5.5 Preserve existing action buttons (Heart/Share) inside EmotionSpacePortal with `absolute top-6 right-6` positioning and `bg-white/50 backdrop-blur` styling. Ensure buttons remain visible over all VisualConfig combinations. **Governance:** UI preservation, no boundary impact.

## 6. Frontend: Result Page Integration

- [x] 6.1 Replace the gray placeholder area in `Result.tsx` (line 169, `bg-slate-100 aspect-square`) with `EmotionSpacePortal` component. Pass `selected.visual` (from `RecommendationItem.visual`) and `emotionAnalysis` as props. **Governance:** Page modification, no boundary impact.

- [x] 6.2 Handle `visual === null` gracefully — when visual config is missing (degraded mode), render the existing gradient background fallback (derive from activity_type, matching current ResumeCard/ReflectionPrompt pattern). **Governance:** Fallback behavior, no boundary impact.

- [x] 6.3 Test full user flow: Home → input emotion → Analysis → Result page shows emotion-filtered visual. Verify transitions between recommendation cards. Verify degraded mode fallback. **Governance:** Integration validation, no boundary impact.

## 7. End-to-End Validation

- [x] 7.1 Run backend unit tests (`pytest backend/tests/unit/test_emotion_visual_mapper.py`) — all pass. **Governance:** Test validation.

- [ ] 7.2 Start backend and frontend dev servers

- [ ] 7.3 Verify backwards compatibility
