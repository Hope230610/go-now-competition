## MODIFIED Requirements

### Requirement: Emotion Route Result Page
The frontend SHALL render a Recovery Route Result Page that displays 2–3 route cards after the user triggers recovery route generation. The page header SHALL frame the output as a "恢复路径" (recovery path) rather than generic "路线" (route). The page SHALL display the user's RecoveryGoal with a brief explanation at the top.

#### Scenario: Page displays recovery-framed routes
- **WHEN** the route planning API returns 2 routes with recovery_goal="RESTORE_ENERGY"
- **THEN** the page header SHALL say "为你生成了恢复路径" and display the RecoveryGoal explanation "帮助你从疲惫状态恢复一点能量"

#### Scenario: Page handles empty routes
- **WHEN** the route planning API returns an empty routes array
- **THEN** the page SHALL display a friendly message: "当前区域暂无足够地点生成恢复路径，试试换个时间或扩大范围"

#### Scenario: Recovery goal explanation card
- **WHEN** the API returns a recovery_goal field
- **THEN** the page SHALL display a recovery goal card at the top with the goal label and a one-line explanation of the recovery intent

### Requirement: Route card component
Each route card SHALL display: route title (recovery-framed, e.g., "安静恢复路线" not "推荐路线"), total estimated time, total walking distance, overall score (as a visual indicator), a recovery narrative summary, and a per-step recovery description in the expanded view.

#### Scenario: Route card with recovery framing
- **WHEN** a route has 3 stops, 2km distance, 3 hours, score 0.85, recovery_goal=RESTORE_ENERGY
- **THEN** the card shows: title "安静恢复路线", "约3小时 · 步行2km · 恢复指数85%"

#### Scenario: Route card visual hierarchy
- **WHEN** multiple route cards are displayed
- **THEN** the highest-scoring route SHALL be visually emphasized (top position) with a "推荐" badge

### Requirement: Route timeline component
Each route card SHALL contain a vertical timeline showing each stop with: stop name, stop type icon, estimated arrival time, recommended dwell duration, and a recovery-focused stop reason. The stop reason SHALL explain the recovery purpose of this step, not just describe the place.

#### Scenario: Timeline with recovery-focused reasons
- **WHEN** a route has stops: cafe (14:00, 30min) → park (14:45, 45min) → riverside (15:45, 30min)
- **THEN** the timeline shows three nodes with recovery reasons: "先找一个安静的空间，让身心慢下来" / "在自然环境中坐一会儿" / "沿着水边走一走"

#### Scenario: Timeline stop reason reflects recovery arc
- **WHEN** stop_type is "light_activity" in a fatigue recovery route
- **THEN** stop reason SHALL explain how this activity transitions from rest to gentle engagement (e.g., "轻度活动让身体慢慢苏醒")

## ADDED Requirements

### Requirement: Recovery route CTA on Result page
The Result page SHALL display a "生成恢复路线" button alongside the existing "出发 →" CTA. When tapped, the button SHALL navigate to the `/routes` page with the current emotion analysis context, triggering recovery route generation.

#### Scenario: CTA button visibility
- **WHEN** the user views the Result page with valid emotion analysis
- **THEN** a "生成恢复路线" button SHALL be visible below the primary recommendation card

#### Scenario: CTA triggers route generation
- **WHEN** the user taps "生成恢复路线"
- **THEN** the frontend SHALL navigate to `/routes` with the current emotion and location context, and the RouteResult page SHALL call the recovery route generator

#### Scenario: CTA coexists with primary CTA
- **WHEN** both "出发 →" and "生成恢复路线" are displayed
- **THEN** "出发 →" SHALL remain the primary CTA (larger, darker), "生成恢复路线" SHALL be a secondary CTA (outlined or subtle style)

### Requirement: Recovery narrative display in route card
Each expanded route card SHALL display a step-by-step recovery narrative showing: step number, scene type, estimated duration, and a recovery-focused description. The narrative SHALL use a timeline visual distinct from the stop timeline.

#### Scenario: Recovery narrative structure
- **WHEN** a route has 3 steps
- **THEN** the narrative displays: "第一步：慢走15分钟，让身体放松下来" / "第二步：在安静空间停留30分钟" / "第三步：沿水边散步20分钟"

#### Scenario: Narrative uses recovery language
- **WHEN** displaying recovery narrative
- **THEN** the language SHALL be warm, supportive, and focused on the recovery benefit (not the place name or logistics)

### Requirement: Recovery goal display label
The system SHALL display the RecoveryGoal as a Chinese label on the route page: RESTORE_ENERGY→"恢复能量", REDUCE_STIMULATION→"降低刺激", LIGHT_SOCIAL→"轻度社交", RELEASE_PRESSURE→"释放压力", SEEK_NOVELTY→"寻找新鲜".

#### Scenario: Goal label in header
- **WHEN** recovery_goal is RESTORE_ENERGY
- **THEN** the route page header SHALL include "恢复能量" as a tag or subtitle

#### Scenario: Goal label in route card
- **WHEN** a route card is displayed
- **THEN** the card SHALL show the recovery goal label as a badge or subtitle
