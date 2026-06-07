## MODIFIED Requirements

### Requirement: 多维度成本计算
ConstraintSolver MUST 计算以下维度：time_cost（总时间含步行+停留）、walk_cost（总步行距离）、budget_cost（总消费估算）、queue_cost（基于 UGC wait_risk 的排队风险）。budget_level 参数 MUST 接受字符串值 "low"/"medium"/"high" 并在内部归一化为整数 1/2/3 进行算术运算。禁止在任何代码路径对 budget_level 执行字符串与整数的混合比较。

#### Scenario: budget_level 字符串正确归一化
- **WHEN** ConstraintSet.budget_level="medium" 传入 ConstraintSolver
- **THEN** _evaluate_budget() MUST 内部将其映射为整数 2，budget_cost 计算 MUST 使用数值比较而非字符串比较

#### Scenario: budget_level 归一化覆盖所有路径
- **WHEN** 约束松弛触发 budget_level 递增
- **THEN** 松弛逻辑 MUST 先归一化为整数，执行 min(3, normalized + 1)，再映射回字符串

#### Scenario: 排队成本基于 UGC
- **WHEN** 路线中某 POI 的 UGC wait_risk=0.8，用户 queue_tolerance="low"
- **THEN** queue_cost 维度 MUST 对该 POI 产生 >= 0.6 的惩罚分

#### Scenario: 预算成本估算
- **WHEN** 路线含 3 个 POI，price_level 分别为 "$" "$$" "$"，用户 budget_level="medium"
- **THEN** budget_cost 维度 MUST 计算总消费等级与用户预算的匹配度

### Requirement: 约束松弛策略
当严格约束导致候选路线不足 3 条时，系统 SHALL 自动松弛约束并标记松弛项。松弛优先级：budget → queue → walk → time。QueueTolerance 枚举 MUST 包含 "high" 值，用于完全松弛场景。松弛过程中的 budget_level 和 queue_tolerance 操作 MUST 使用类型安全的归一化映射，禁止字符串算术运算。

#### Scenario: 自动松弛 budget_level 安全递增
- **WHEN** 严格约束下可行路线 < 3 条，当前 budget_level="low"
- **THEN** 系统 MUST 归一化为整数 1，递增为 2，映射回 "medium"，ConstraintSet 构造 MUST 不抛出 TypeError

#### Scenario: queue_tolerance 松弛到 high
- **WHEN** budget 松弛后仍不足 3 条，需要松弛 queue
- **THEN** 系统 MUST 设置 queue_tolerance=QueueTolerance.HIGH，ConstraintSet 构造 MUST 不抛出 Pydantic ValidationError

#### Scenario: 松弛标记
- **WHEN** 某条路线因约束松弛而通过
- **THEN** ConstraintResult.violations MUST 包含松弛的约束项及其松弛幅度
