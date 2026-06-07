## Why

Go Now can recommend, but it cannot remember. Each session is stateless — the system never tells the user "I remember you went out last Tuesday and felt better." Without memory, there is no journey, no recovery trajectory, and no reason to return. The product remains an AI recommendation tool rather than an AI lifestyle product.

The data already exists: `Recommendation.went_outcome`, `satisfaction`, `mood_after`, and `UserBehaviorState.trajectory` are all populated by the feedback loop. But this data is never surfaced to the user and critical context (`location_name`, `activity_type`) is discarded at persist time.

## What Changes

- **Persist recommendation context**: `pipeline_adapter` now writes `location_name`, `activity_type`, `estimated_duration`, and `space_archetype` into `RecommendationItem.metadata_` JSONB at persist time. No new columns.
- **Memory Summary API**: `GET /api/v1/user/memory/summary` — returns last outing, days since outing, total outings, streak, and a rule-based `trajectory_hint` (improving/stable/struggling). Never exposes raw momentum values.
- **Timeline API**: `GET /api/v1/user/memory/timeline` — returns completed outings as a recovery trajectory, not an activity log. Only `went_out=true` + feedback completed entries.
- **Discovery Feed API**: `GET /api/v1/discovery/feed` — hybrid emotional feed with three sections: (1) emotion-space curation from existing archetypes, (2) ambient memory from user history, (3) contextual suggestions from time/behavior_state. Rule-based, no LLM.
- **Discovery page**: New frontend route `/discover` with the three-section feed.
- **Footprint page**: New frontend route `/footprint` showing the timeline as a recovery trajectory visualization.
- **Bottom navigation**: Activate routing for "发现" and "足迹" tabs.
- **Home ambient memory**: Subtle memory surface on Home page ("你上次出门是3天前，在公园，感觉还不错").

## Capabilities

### New Capabilities
- `recovery-memory`: Backend APIs for memory summary and timeline — reading existing Recommendation + UserBehaviorState data, rule-based trajectory hint generation, and recommendation context persistence.
- `discovery-feed`: Rule-based emotional discovery feed — emotion-space curation from archetypes, ambient memory surfacing, contextual suggestions. No LLM, no personalization ranking.
- `footprint-timeline`: Frontend journey timeline — recovery trajectory visualization, emotion-before/after display, outing history. Not a statistics dashboard.

### Modified Capabilities
- `event-backbone`: RecommendationItem metadata persistence scope expanded to include location_name, activity_type, space_archetype. No schema change — JSONB field already exists.
- `feedback-collection`: No requirement changes, but timeline queries depend on feedback_status=COMPLETED filtering.

## Impact

- **Backend**: `pipeline_adapter.py` (persist logic), `recommendation.py` (repository queries), 3 new API endpoints, 2 new service modules.
- **Frontend**: 2 new pages (Discover, Footprint), Layout.tsx navigation, Home.tsx ambient memory surface, ~6 new components.
- **Database**: No migration. All new data stored in existing JSONB `metadata_` field.
- **Dependencies**: No new packages.
- **Governance**: No pipeline changes. No new LLM calls. Safety/Governance layers untouched. Spec-driven pipeline remains frozen.
