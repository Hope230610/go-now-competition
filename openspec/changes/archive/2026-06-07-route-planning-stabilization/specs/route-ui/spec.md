## MODIFIED Requirements

### Requirement: Emotion Route Result Page
前端 SHALL 升级路线结果页：显示 3 条路线卡片（恢复优先/探索优先/效率优先），页面头部展示 RecoveryGoal 解释。路线卡片 MUST 显示策略标签（如"恢复优先"、"探索优先"、"效率优先"），帮助用户理解差异。前端 RoutePlanData 类型 MUST 包含 departure_probability 字段。RouteScoreBreakdown 类型 MUST 包含 history_affinity 字段。ConstraintSet 类型 MUST 包含 budget_level 字段。RoutePlanRequest 类型 MUST 包含 departure_time 和 weather 字段。所有 route 组件中 MUST NOT 使用 `any` 类型断言。

#### Scenario: 3 条策略差异化路线
- **WHEN** 路线规划 API 返回 3 条路线
- **THEN** 每条路线卡片 MUST 显示策略标签，3 条路线的策略标签 MUST 不完全相同

#### Scenario: departure_probability 类型安全访问
- **WHEN** RouteCard 组件读取 route.departure_probability
- **THEN** MUST 通过类型化字段访问，MUST NOT 使用 `(route as any).departure_probability`

#### Scenario: history_affinity 在评分展示中可见
- **WHEN** 路线评分分解展示
- **THEN** MUST 包含 history_affinity 维度的显示（如有值）

#### Scenario: Page handles empty routes
- **WHEN** the route planning API returns an empty routes array
- **THEN** the page SHALL display a friendly message: "当前区域暂无足够地点生成恢复路径，试试换个时间或扩大范围"

### Requirement: Route card component
路线卡片 SHALL 升级显示：策略标签、路线标题、预估时间、步行距离、综合评分（视觉指标）、UGC 特征摘要（如"环境安静 · 排队少"）、恢复叙事摘要。展开视图 MUST 包含 UGC 维度评分条。RouteCard MUST NOT 使用 `any` 类型断言访问 departure_probability。

#### Scenario: UGC 特征摘要
- **WHEN** 路线中 80% 以上 POI 的 UGC quiet_score > 0.7
- **THEN** 卡片 MUST 显示"环境安静"标签

#### Scenario: UGC 维度评分条
- **WHEN** 展开路线卡片
- **THEN** MUST 显示 ugc_fit 维度的细分评分（quiet_score/crowd_score/wait_risk 的路线均值）

#### Scenario: 类型安全的 departure_probability
- **WHEN** RouteCard 需要显示出发概率
- **THEN** MUST 从 route.departure_probability（类型为 number | undefined）直接读取，MUST NOT 使用 any 断言

### Requirement: Route timeline component
时间轴组件 MUST 使用 API 返回的 departure_time 计算到达时间，替代当前硬编码的 14:00 基准时间。时间轴 MUST 显示每个 POI 的 UGC 排队风险提示（当 wait_risk > 0.7 时）。时间轴 MUST 展示出发时间、POI 顺序、停留时间、交通方式、总耗时、路线评分。

#### Scenario: 使用真实出发时间
- **WHEN** API 返回 departure_time="15:30"，第一个 stop dwell=30min，leg walk=15min
- **THEN** 第一个 stop 到达时间 MUST 为 15:30，第二个 stop 到达时间 MUST 为 16:15

#### Scenario: 排队风险提示
- **WHEN** 某 POI 的 UGC wait_risk=0.8
- **THEN** 时间轴 MUST 在该 stop 显示"可能需要排队"警告

#### Scenario: 完整时间轴信息
- **WHEN** 路线包含 3 个 POI
- **THEN** 时间轴 MUST 展示：出发时间、每个 POI 名称及顺序、每个 POI 停留时间、每段交通方式（步行/骑行）、总耗时、路线综合评分

### Requirement: Route compare view
路线对比视图 MUST 使用类型化字段访问 departure_probability，MUST NOT 使用 `any` 断言。评分维度动态索引 MUST 通过类型化的 Record 或索引签名实现。

#### Scenario: 类型安全的对比维度
- **WHEN** RouteCompareView 渲染路线对比
- **THEN** MUST 通过类型化接口访问 route_score.breakdown 的各维度，MUST NOT 使用 `(breakdown as any)[key]`

### Requirement: 路线对比视图
前端 SHALL 提供路线对比视图，在同一屏幕上展示 3 条路线的核心维度评分雷达图或对比表格，帮助用户快速决策。

#### Scenario: 维度对比
- **WHEN** 3 条路线均已返回
- **THEN** 对比视图 MUST 显示每条路线的 emotion_fit/preference_fit/ugc_fit/distance_cost/time_cost/novelty 六维评分

#### Scenario: 差异高亮
- **WHEN** 路线 A 的 ugc_fit 显著高于路线 B（差距 > 0.2）
- **THEN** 对比视图 MUST 高亮该差异维度
