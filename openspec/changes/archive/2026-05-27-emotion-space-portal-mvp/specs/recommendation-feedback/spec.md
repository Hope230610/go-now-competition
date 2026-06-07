## MODIFIED Requirements

### Requirement: RecommendationItem response SHALL include visual configuration

The `RecommendationItemResponse` schema SHALL include an optional `visual` field containing a `VisualConfig` object. This field provides the frontend with all data needed to render the EmotionSpacePortal visual area for each recommendation.

**Schema extension:**
```
visual: VisualConfig | None = None
```

When `visual` is `None`, the frontend SHALL fall back to the existing placeholder behavior (gradient background based on activity_type).

#### Scenario: Successful recommendation includes visual config
- **WHEN** the analyze endpoint returns recommendations in `normal` runtime mode
- **THEN** each `RecommendationItemResponse` in the `recommendations` list SHALL include a populated `visual` field with a valid `VisualConfig`
- **AND** the VisualConfig SHALL be consistent with the recommendation's emotion and place context

#### Scenario: Degraded mode omits visual config
- **WHEN** the analyze endpoint returns recommendations in `fallback` or `degraded` runtime mode
- **THEN** the `visual` field SHALL be `None`
- **AND** the frontend SHALL use the fallback placeholder rendering

#### Scenario: Visual config does not break existing API consumers
- **WHEN** an existing frontend version (pre-EmotionSpacePortal) receives a response with `visual` populated
- **THEN** the response SHALL remain valid JSON
- **AND** the extra `visual` field SHALL be safely ignored by consumers that do not parse it
