## MODIFIED Requirements

### Requirement: 多策略评分排序
RouteOptimizer MUST 使用新评分公式：`score = emotion_fit * 0.20 + preference_fit * 0.15 + ugc_fit * 0.10 + distance_cost * 0.10 + time_cost * 0.08 + novelty * 0.07 + crowd_risk * 0.10 + recovery_value * 0.20`。`distance_cost` 和 `time_cost` 维度 MUST 优先使用高德驾行/步行时间 API 的真实路网时间数据。当高德 API 不可用时 MUST 回退到 Haversine 直线距离估算。对候选路线评分后取 Top 10。

#### Scenario: 评分排序
- **WHEN** 生成 100 条候选路线
- **THEN** 系统 MUST 对每条路线计算综合评分，按降序排列，返回 Top 10

#### Scenario: 真实路网时间评分
- **WHEN** 路线 A 的高德真实总时间为 90 分钟，路线 B 为 120 分钟，约束 time_budget=100 分钟
- **THEN** 路线 A 的 time_cost 维度 MUST 显著高于路线 B（差距 >= 0.15）

#### Scenario: ugc_fit 纳入评分
- **WHEN** 路线 A 的 POI 全部有 UGC 数据（wait_risk 均 < 0.3），路线 B 无 UGC 数据
- **THEN** 路线 A 的 ugc_fit 维度 MUST 显著高于路线 B（差距 >= 0.1）

#### Scenario: preference_fit 基于偏好画像
- **WHEN** 用户有偏好画像（history 中 park 类型偏好 = 0.8）
- **THEN** 包含 park 类型 POI 的路线 MUST 在 preference_fit 维度获得加分

#### Scenario: API 回退不影响评分流程
- **WHEN** 高德路网时间 API 不可用
- **THEN** 评分 MUST 继续使用 Haversine 估算，MUST NOT 因 API 失败中断评分流程
