## Why

Go Now's AI pipeline is stateless across sessions. Every recommendation starts fresh — the system never references what happened before. This prevents users from feeling "remembered," which is the core emotional differentiator for an AI companion product. We need a minimal cross-session continuity layer that creates gentle recognition without surveillance.

The data already exists (feedback signals in `Recommendation`, emotion context in `EmotionAnalysis`). The prompt infrastructure already exists (`{{behavioral_context}}` in motivation prompt). We only need to enrich the data flowing through the existing channel.

## What Changes

- Add a memory enrichment function that queries the most recent successful outing per user
- Enrich `format_behavioral_context_for_prompt()` with an optional memory snippet block
- Add safety filtering: only recall positive/neutral outcomes, never "worse" or missing feedback
- Define "successful outing" as: `went_outcome=True AND mood_after NOT IN ("worse", None)`
- Max 1 memory recall per session, 14-day lookback window, no synthetic memory
- No new DB tables, no schema migration, no new prompt variables
- Recommendation prompt remains completely stateless (untouched)

## Capabilities

### New Capabilities
- `continuity-recall`: Memory recall layer that queries qualifying outings, builds narrative memory snippets, and injects them into motivation prompt context. Includes safety filtering (no negative recall), cold-start handling, and recency constraints.

### Modified Capabilities
- `recovery-memory`: Extend existing spec to document that memory data now serves dual purpose — API aggregation (existing) AND prompt injection (new). No requirement changes to existing endpoints.

## Impact

- **Code**: `state_loader.py` (enrich format function), `pipeline_adapter.py` (new recall query call), `recommendation.py` repository (new query method)
- **APIs**: None — no new endpoints, no response changes
- **Dependencies**: None — pure internal enrichment
- **Prompt templates**: No changes — `{{behavioral_context}}` variable contract unchanged
- **Governance**: Extends existing behavioral_context contract; no new OpenSpec governance doc needed
- **Tests**: New unit tests for recall safety filter and memory formatting
