## MODIFIED Requirements

### Requirement: Emotion Route Result Page
前端 SHALL 升级路线结果页：显示 3 条差异化路线卡片（恢复优先/探索优先/效率优先），每条路线附带 Tradeoff 标签和自然语言解释。页面头部展示 RecoveryGoal 解释。路线卡片 MUST 显示策略标签（如"恢复优先"、"探索优先"、"效率优先"），帮助用户理解差异。前端 RoutePlanData 类型 MUST 包含 tradeoff 字段（TradeoffResult 结构）。RouteScoreBreakdown 类型 MUST 包含 history_affinity 字段。ConstraintSet 类型 MUST 包含 budget_level 字段。RoutePlanRequest 类型 MUST 包含 departure_time 和 weather 字段。所有 route 组件中 MUST NOT 使用 `any` 类型断言。

#### Scenario: 3 条策略差异化路线
- **WHEN** 路线规划 API 返回 3 条路线
- **THEN** 每条路线卡片 MUST 显示策略标签，3 条路线的策略标签 MUST 不完全相同

#### Scenario: Tradeoff 标签展示
- **WHEN** 路线 API 返回 tradeoff.gains 和 tradeoff.sacrifices
- **THEN** 路线卡片 MUST 展示 gains 标签（绿色）和 sacrifices 标签（橙色），标签为中文描述

#### Scenario: 推荐理由展示
- **WHEN** 路线 API 返回 tradeoff.explanation
- **THEN** 路线卡片 MUST 展示 explanation 作为推荐理由，语气温和有陪伴感

#### Scenario: 策略标签映射
- **WHEN** 路线 1 以 emotion_fit 为主要特征，路线 2 以 novelty 为主要特征
- **THEN** 路线 1 标签为"恢复优先"，路线 2 标签为"探索优先"

#### Scenario: Page handles empty routes
- **WHEN** the route planning API returns an empty routes array
- **THEN** the page SHALL display a friendly message: "当前区域暂无足够地点生成恢复路径，试试换个时间或扩大范围"

### Requirement: Route card component
路线卡片 SHALL 升级显示：策略标签、Tradeoff gain/sacrifice 标签、推荐理由、路线标题、预估时间、步行距离、综合评分（视觉指标）、UGC 特征摘要（如"环境安静 · 排队少"）、恢复叙事摘要。展开视图 MUST 包含 UGC 维度评分条和 Tradeoff 维度对比。RouteCard MUST NOT 使用 `any` 类型断言。Tradeoff gain/sacrifice 标签 MUST 使用颜色编码：gain 标签绿色背景、sacrifice 标签橙色背景。每条路线 MUST 展示多条件评分与优化解释，包括美食质量、排队风险、时间预算、路线效率四个维度的可视化评分条。

#### Scenario: Tradeoff 标签样式
- **WHEN** 路线卡片展示 Tradeoff 标签
- **THEN** gains 标签 MUST 使用绿色背景，sacrifices 标签 MUST 使用橙色背景

#### Scenario: 多条件评分可视化
- **WHEN** 路线卡片展示评分维度
- **THEN** MUST 包含美食质量、排队风险、时间预算、路线效率四个维度的评分条（0-100 分制）

#### Scenario: 优化解释
- **WHEN** 路线 API 返回 tradeoff.explanation
- **THEN** 路线卡片 MUST 在评分维度下方展示 explanation 作为优化解释

#### Scenario: UGC 特征摘要
- **WHEN** 路线中 80% 以上 POI 的 UGC quiet_score > 0.7
- **THEN** 卡片 MUST 显示"环境安静"标签

#### Scenario: UGC 维度评分条
- **WHEN** 展开路线卡片
- **THEN** MUST 显示 ugc_fit 维度的细分评分（quiet_score/crowd_score/wait_risk 的路线均值）

### Requirement: 前端 Replan 交互入口
RouteResult 页面 SHALL 提供"重新规划"按钮和"淘汰此 POI"操作。"重新规划"允许用户触发路线重新规划。"淘汰此 POI"允许用户从路线中移除特定站点并重新生成。按钮 MUST 仅在已有有效路线结果时显示。点击后 MUST 调用对应 API 接口。

#### Scenario: Replan 按钮可见性
- **WHEN** 用户查看有有效路线结果的 RouteResult 页面
- **THEN** "重新规划" 按钮 MUST 在路线卡片区域可见

#### Scenario: 淘汰 POI 操作
- **WHEN** 用户在路线详情中点击某站点的"淘汰"按钮
- **THEN** 前端 MUST 调用 replan 接口，传入该 POI ID 为跳过站点，请求重新生成路线

#### Scenario: Replan 触发请求
- **WHEN** 用户点击"重新规划"按钮
- **THEN** 前端 MUST 调用 `POST /routes/replan`，请求体 MUST 包含 `original_route_id`、`completed_poi_ids`、`replan_reason`

#### Scenario: Replan 成功更新
- **WHEN** replan 接口返回新路线
- **THEN** 页面 MUST 用新路线数据替换当前路线展示，MUST 显示更新后的 Tradeoff 标签和时间线

#### Scenario: Replan 失败处理
- **WHEN** replan 接口返回错误
- **THEN** 页面 MUST 显示友好的错误提示，保留原始路线不变
