## ADDED Requirements

### Requirement: 约束求解接口
系统 SHALL 提供 `evaluate(route_stops: list[UnifiedPOI], constraints: ConstraintSet) -> ConstraintResult` 方法，返回路线的约束满足度评分。ConstraintResult MUST 包含：is_valid（bool）、total_score（0-100）、dimension_scores（各维度评分字典）、violations（违反的约束列表）。

#### Scenario: 完全满足约束
- **WHEN** 路线总时间 120 分钟，约束 time_budget=180 分钟
- **THEN** time_cost 维度评分 MUST >= 80，is_valid 为 True

#### Scenario: 超出时间约束
- **WHEN** 路线总时间 200 分钟，约束 time_budget=180 分钟
- **THEN** time_cost 维度评分 MUST < 50，violations 列表 MUST 包含 "time_exceeded"

#### Scenario: 边界情况
- **WHEN** 路线总时间恰好等于 time_budget（180=180）
- **THEN** is_valid MUST 为 True，time_cost 评分 MUST >= 60

### Requirement: 多维度成本计算
ConstraintSolver MUST 计算以下维度：time_cost（总时间含步行+停留）、walk_cost（总步行距离）、budget_cost（总消费估算）、queue_cost（基于 UGC wait_risk 的排队风险）。

#### Scenario: 排队成本基于 UGC
- **WHEN** 路线中某 POI 的 UGC wait_risk=0.8，用户 queue_tolerance="low"
- **THEN** queue_cost 维度 MUST 对该 POI 产生 >= 0.6 的惩罚分

#### Scenario: 预算成本估算
- **WHEN** 路线含 3 个 POI，price_level 分别为 "$" "$$" "$"，用户 budget_level=2
- **THEN** budget_cost 维度 MUST 计算总消费等级与用户预算的匹配度

### Requirement: 约束松弛策略
当严格约束导致候选路线不足 3 条时，系统 SHALL 自动松弛约束并标记松弛项。松弛优先级：budget → queue → walk → time。

#### Scenario: 自动松弛
- **WHEN** 严格约束下可行路线 < 3 条
- **THEN** 系统 MUST 按优先级逐项松弛（每次放宽 20%），直到可行路线 >= 3 条或所有约束已松弛至最大值

#### Scenario: 松弛标记
- **WHEN** 某条路线因约束松弛而通过
- **THEN** ConstraintResult.violations MUST 包含松弛的约束项及其松弛幅度
