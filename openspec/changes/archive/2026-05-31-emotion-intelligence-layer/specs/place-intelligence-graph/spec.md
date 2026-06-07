## ADDED Requirements

### Requirement: Adaptive edge weight update from feedback
Graph edge weights (place_atmosphere_edges, atmosphere_emotion_edges, emotion_need_edges, need_scene_edges) SHALL be updated from three feedback sources: explicit user feedback (confirm/dismiss), implicit behavioral signals (visit, dwell time, navigation completion), and aggregate outcome data.

#### Scenario: Positive feedback increases edge weight
- **WHEN** user confirms a recommendation that traversed edge place_123 → atmosphere_safety with weight 0.7
- **THEN** the edge weight increases to min(0.7 + 0.03, 1.0) with source updated to "feedback"

#### Scenario: Negative feedback decreases edge weight
- **WHEN** user dismisses a recommendation that traversed edge place_456 → atmosphere_release with weight 0.6
- **THEN** the edge weight decreases to max(0.6 - 0.05, 0.0) with audit log entry

#### Scenario: Bounded weight changes
- **WHEN** multiple feedback signals would change a weight by >0.1 in a single update cycle
- **THEN** the change is clamped to ±0.1 per cycle to prevent oscillation

### Requirement: Temporal edge weight decay
Graph edge weights SHALL decay over time based on the recency of supporting evidence. Edges with no recent reinforcement lose weight gradually.

#### Scenario: Decay for inactive edges
- **WHEN** an edge has weight 0.8 and no feedback events in 60 days
- **THEN** weight decays to 0.8 × e^(-0.01 × 60) ≈ 0.44, reflecting reduced confidence without recent validation

#### Scenario: Active edges resist decay
- **WHEN** an edge has weight 0.8 and received feedback 3 days ago
- **THEN** weight decays to 0.8 × e^(-0.01 × 3) ≈ 0.78, minimal decay due to recent activity

#### Scenario: Floor at minimum weight
- **WHEN** a decaying edge reaches weight 0.05
- **THEN** the edge is marked "stale" but not removed; it can be reactivated by new feedback

### Requirement: Confidence scoring per edge
Each graph edge SHALL carry a confidence score based on: observation_count (more data = higher confidence), source_agreement (multiple sources agreeing = bonus), and recency (recent evidence = higher confidence).

#### Scenario: High-confidence edge from multiple sources
- **WHEN** edge has 200 observations from feedback (0.8), 150 from behavioral signals (0.75), and 100 from seed data (0.9)
- **THEN** composite confidence = weighted average with agreement bonus, yielding confidence > 0.85

#### Scenario: Low-confidence new edge
- **WHEN** edge has 5 observations from inference only (0.6)
- **THEN** confidence = 0.35 (low count, single source, no agreement)

### Requirement: Cross-user edge aggregation with privacy
Edge weight updates SHALL be aggregated across users with privacy guarantees. Individual user feedback is never exposed; only aggregate statistics update graph weights.

#### Scenario: Aggregate update from population data
- **WHEN** 50 users in a city provide positive feedback for place → atmosphere "safety" edge in the past week
- **THEN** the edge weight is updated based on the aggregate signal (50 confirmations, 10 dismissals = net positive update)

#### Scenario: Privacy threshold enforcement
- **WHEN** fewer than 10 users contribute feedback for an edge in the aggregation window
- **THEN** no weight update is applied; the data is held until the threshold is met to prevent individual behavior inference

### Requirement: Graph health monitoring
The system SHALL compute graph health metrics: edge coverage (percentage of places with complete graph paths), weight distribution balance (no single atmosphere dominates > 40% of edges), stale edge ratio (edges below 0.1 weight), and feedback coverage (percentage of edges with feedback vs seed-only).

#### Scenario: Coverage gap detected
- **WHEN** edge coverage drops below 70% for a city
- **THEN** a health alert is logged identifying the missing edge types and affected places

#### Scenario: Dominance detected
- **WHEN** atmosphere "safety" appears in > 45% of all place_atmosphere_edges
- **THEN** a dominance alert is logged; the system should review whether other atmospheres are underrepresented
