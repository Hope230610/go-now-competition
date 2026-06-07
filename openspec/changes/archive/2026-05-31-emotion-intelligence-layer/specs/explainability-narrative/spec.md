## ADDED Requirements

### Requirement: Temporal narrative generation
The explainability layer SHALL generate narratives that connect past, present, and future across sessions. Each recommendation explanation includes: (1) reference to relevant past outcomes, (2) current emotional state interpretation, and (3) expected future benefit.

#### Scenario: Cross-session narrative
- **WHEN** recommending a quiet cafe to a fatigued user who had a positive outcome at a similar space last week
- **THEN** the narrative includes: "上周你去了朝阳大悦城的XX咖啡馆后感觉好了很多。现在你看起来也很疲惫，这家店的氛围类似，应该也能帮你放松"

#### Scenario: First-session narrative (no history)
- **WHEN** a new user has no session history
- **THEN** the narrative omits past references and focuses on present + future: "你现在看起来需要安静的空间休息一下，这个地方很适合"

#### Scenario: Multi-session trend narrative
- **WHEN** a user has had 3 consecutive sessions with decreasing fatigue outcomes (improving trend)
- **THEN** the narrative acknowledges progress: "你最近几次出门后情绪都有好转，继续保持"

### Requirement: Counterfactual explanation
The explainability layer SHALL generate "why not X?" explanations when the user asks or when the system detects potential confusion. Counterfactual explanations reference the scoring rejection reasons.

#### Scenario: Why not the popular option
- **WHEN** the system recommends a quiet cafe but the user's most-visited place is a busy mall
- **THEN** the counterfactual explanation: "你常去的XX商场今天不太适合——你现在需要的是安静休息，商场的热闹可能会让你更累"

#### Scenario: Why not the nearest option
- **WHEN** a closer place was scored lower than the recommended place
- **THEN** the counterfactual explanation: "虽然附近有一家更近的店，但它的氛围不太匹配你现在的状态"

#### Scenario: Weather-based counterfactual
- **WHEN** outdoor spaces were scored low due to rain
- **THEN** the counterfactual: "今天下雨，户外空间不太合适，所以推荐了这个室内空间"

### Requirement: Graph path explainability
Each recommendation SHALL include a complete graph path explanation showing the reasoning chain from emotion through to place selection. The path is assembled from edge explainability templates.

#### Scenario: Full graph path explanation
- **WHEN** the recommendation traverses: emotion "fatigue" → need "recovery" → scene "quiet_recovery" → atmosphere "cozy_enclosure" → place "XX Cafe"
- **THEN** the explanation assembles: "你感到疲惫[情绪]→需要休息[需求]→安静恢复的场景[场景]→温馨封闭的氛围[氛围]→这家咖啡馆[地点]"

#### Scenario: Partial graph path
- **WHEN** some edges lack explainability templates (e.g., newly seeded place)
- **THEN** the explanation includes available segments and uses generic text for missing segments

### Requirement: Explanation confidence annotation
Each explanation field SHALL carry a confidence annotation indicating how well the explanation is supported by data: high (≥0.8, multiple data sources), medium (0.5-0.8, limited data), low (<0.5, inference only).

#### Scenario: High confidence explanation
- **WHEN** the explanation is based on a graph path with 200+ feedback events and 0.9 edge weights
- **THEN** each field in the explanation is annotated with confidence "high"

#### Scenario: Low confidence new user
- **WHEN** the explanation relies on population-level defaults for a cold-start user
- **THEN** each field is annotated with confidence "low" and the UI can adjust presentation accordingly (e.g., "很多人在这种情况下觉得..." rather than "你应该...")

### Requirement: Explanation personalization over time
The explainability layer SHALL adapt its narrative style based on user interaction with explanations. Users who engage with past-reference explanations get more cross-session context; users who prefer brief explanations get shorter narratives.

#### Scenario: User engages with detailed explanations
- **WHEN** a user's dwell time on explanation text is >3 seconds in 5+ sessions
- **THEN** the explanation generation favors longer narratives with more cross-session context

#### Scenario: User skips explanations
- **WHEN** a user's dwell time on explanation text is <1 second in 5+ sessions
- **THEN** the explanation generation reduces to single-sentence summaries
