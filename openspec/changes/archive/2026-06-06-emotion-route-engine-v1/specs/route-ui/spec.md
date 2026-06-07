## MODIFIED Requirements

### Requirement: Emotion Route Result Page
前端 SHALL 升级路线结果页：显示 3 条路线卡片（恢复优先/探索优先/效率优先），页面头部展示 RecoveryGoal 解释。路线卡片 MUST 显示策略标签（如"恢复优先"、"探索优先"、"效率优先"），帮助用户理解差异。

#### Scenario: 3 条策略差异化路线
- **WHEN** 路线规划 API 返回 3 条路线
- **THEN** 每条路线卡片 MUST 显示策略标签，3 条路线的策略标签 MUST 不完全相同

#### Scenario: 策略标签映射
- **WHEN** 路线 1 以 emotion_fit 为主要特征，路线 2 以 novelty 为主要特征
- **THEN** 路线 1 标签为"恢复优先"，路线 2 标签为"探索优先"

#### Scenario: Page handles empty routes
- **WHEN** the route planning API returns an empty routes array
- **THEN** the page SHALL display a friendly message: "当前区域暂无足够地点生成恢复路径，试试换个时间或扩大范围"

### Requirement: Route card component
路线卡片 SHALL 升级显示：策略标签、路线标题、预估时间、步行距离、综合评分（视觉指标）、UGC 特征摘要（如"环境安静 · 排队少"）、恢复叙事摘要。展开视图 MUST 包含 UGC 维度评分条。

#### Scenario: UGC 特征摘要
- **WHEN** 路线中 80% 以上 POI 的 UGC quiet_score > 0.7
- **THEN** 卡片 MUST 显示"环境安静"标签

#### Scenario: UGC 维度评分条
- **WHEN** 展开路线卡片
- **THEN** MUST 显示 ugc_fit 维度的细分评分（quiet_score/crowd_score/wait_risk 的路线均值）

### Requirement: Route timeline component
时间轴组件 MUST 使用 API 返回的 departure_time 计算到达时间，替代当前硬编码的 14:00 基准时间。时间轴 MUST 显示每个 POI 的 UGC 排队风险提示（当 wait_risk > 0.7 时）。

#### Scenario: 使用真实出发时间
- **WHEN** API 返回 departure_time="15:30"，第一个 stop dwell=30min，leg walk=15min
- **THEN** 第一个 stop 到达时间 MUST 为 15:30，第二个 stop 到达时间 MUST 为 16:15

#### Scenario: 排队风险提示
- **WHEN** 某 POI 的 UGC wait_risk=0.8
- **THEN** 时间轴 MUST 在该 stop 显示"可能需要排队"警告

## ADDED Requirements

### Requirement: 路线对比视图
前端 SHALL 提供路线对比视图，在同一屏幕上展示 3 条路线的核心维度评分雷达图或对比表格，帮助用户快速决策。

#### Scenario: 维度对比
- **WHEN** 3 条路线均已返回
- **THEN** 对比视图 MUST 显示每条路线的 emotion_fit/preference_fit/ugc_fit/distance_cost/time_cost/novelty 六维评分

#### Scenario: 差异高亮
- **WHEN** 路线 A 的 ugc_fit 显著高于路线 B（差距 > 0.2）
- **THEN** 对比视图 MUST 高亮该差异维度

### Requirement: 路线地图展示
前端 SHALL 在路线卡片展开视图中展示地图，标注路线中的 POI 点位和步行路径。地图使用高德 JS API。

#### Scenario: 地图显示 POI 标注
- **WHEN** 展开路线卡片
- **THEN** 地图 MUST 显示路线中所有 POI 的标注点，按顺序编号

#### Scenario: 步行路径连线
- **WHEN** 路线有 3 个 POI
- **THEN** 地图 MUST 用线段连接相邻 POI，线段标注步行时间

### Requirement: Recovery route CTA on Result page
The Result page SHALL display a "生成恢复路线" button alongside the existing "出发 →" CTA。当用户点击时，导航到 `/routes` 页面并传递当前情绪分析上下文。

#### Scenario: CTA 按钮可见性
- **WHEN** 用户查看有有效情绪分析的 Result 页面
- **THEN** "生成恢复路线" 按钮 MUST 在主推荐卡片下方可见

#### Scenario: CTA 触发路线生成
- **WHEN** 用户点击 "生成恢复路线"
- **THEN** 前端 MUST 导航到 `/routes` 并传递 emotion 和 location 上下文

### Requirement: Recovery goal display label
系统 SHALL 显示 RecoveryGoal 中文标签：RESTORE_ENERGY→"恢复能量", REDUCE_STIMULATION→"降低刺激", LIGHT_SOCIAL→"轻度社交", RELEASE_PRESSURE→"释放压力", SEEK_NOVELTY→"寻找新鲜"。

#### Scenario: 标签显示
- **WHEN** recovery_goal 为 RESTORE_ENERGY
- **THEN** 路线页头部 MUST 包含 "恢复能量" 标签
