## Why

The recommendation pipeline has three independent scoring systems, two parallel scene/archetype naming schemes, and no first-class Atmosphere entity. These fragmented layers prevent the system from building a coherent emotional geography — the core intelligence moat that connects Emotion → Need → Scene → Place → Action. Unifying them into an Emotion Space Map is the prerequisite for behavior learning, explainability, and city-scale expansion.

## What Changes

- Introduce `Atmosphere` as a first-class entity with 5 groups (Safety, Release, Exploration, Connection, Observation), replacing the scattered JSONB/dict approach in PlaceEmotion.contextual_attrs and category_affordance_mapping.py
- Unify the two parallel resolution paths (SceneResolutionService: emotion_tags → scene_ids; EmotionSpaceMatcher: cognitive_dims → archetype_ids) into a single Emotion → Need → Scene → Place graph with canonical IDs
- Replace three fragmented scoring formulas (ScoringService, ScenePlaceMatcher, POIRetrievalService) with a single `RecommendationScore` model: `f(Affinity, NeedMatch, DistanceDecay, PreferenceWeight, Popularity, Confidence)`
- Add Need dimension scores (Recovery, Exploration, Connection, Release) to every Place entry, enabling need-driven retrieval
- Define explainability metadata templates on the graph edges, reusable by LLM generation
- Add visualization schemas (heatmap, cluster, distribution) for debugging/observability — not user-facing
- Define daily/weekly/monthly update loops for preference refresh, atmosphere validation, and graph drift correction

## Capabilities

### New Capabilities
- `emotion-space-graph`: Unified graph schema connecting Place → Atmosphere → Emotion → Need → Scene with edge definitions, weight strategy, and canonical ID mapping between scene_ids and archetype_ids
- `atmosphere-classification`: First-class Atmosphere model with 5 groups, meaning/state/scene mappings, spatial-temporal properties, and POI category coverage rules
- `unified-place-scoring`: Single RecommendationScore formula replacing ScoringService + ScenePlaceMatcher + POIRetrievalService, with explainable component breakdown
- `emotion-space-observability`: Visualization schemas (heatmap, cluster graph, need/atmosphere distribution, affinity overlay) and daily/weekly/monthly data update workflows for debugging and validation

### Modified Capabilities
- `scene-model`: Add atmosphere_requirements, need_dimensions, and canonical archetype_id bridge fields to Scene entity
- `scene-place-matching`: Unify scoring path with EmotionSpaceMatcher; single formula replaces parallel systems
- `place-data-system`: Add structured atmosphere field and need_scores to Place model; move atmosphere from PlaceEmotion.contextual_attrs to Place
- `discovery-feed`: Include emotion space dimensions and explainability metadata in feed response

## Impact

- **Models**: New `Atmosphere` table; `Place` gains `atmosphere_id` FK and `need_scores` JSONB; `Scene` gains `atmosphere_requirements` and `archetype_id` bridge; 29th Alembic migration
- **Services**: `ScenePlaceMatcher`, `POIRetrievalService`, `NearbySearchService`, `ScoringService` refactored to delegate to unified scorer; `place_lookup.py` and `poi_retrieval_service.py` hardcoded ARCHETYPE_TO_EMOTION dicts eliminated
- **APIs**: `discovery.py` response schema gains space dimensions; new `/emotion-space/` debug endpoints for visualization
- **Governance**: All new dimensions inherit existing PROHIBITED_DIMENSIONS enforcement; atmosphere classification must not include personality/mental health labels; scoring model explanation chain must be auditable
- **Dependencies**: No new external dependencies; uses existing PostgreSQL JSONB + SQLAlchemy
