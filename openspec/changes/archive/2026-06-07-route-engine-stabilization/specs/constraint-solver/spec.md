## MODIFIED Requirements

### Requirement: 多维度成本计算
ConstraintSolver MUST 计算以下维度：time_cost（总时间含步行+停留）、walk_cost（总步行距离）、budget_cost（总消费估算）、queue_cost（基于 UGC wait_risk 的排队风险）。budget_level 参数 MUST 接受字符串值 "low"/"medium"/"high" 并在内部归一化为整数 1/2/3 进行算术运算。禁止在任何代码路径对 budget_level 执行字符串与整数的混合比较。queue_cost 的 `tolerance_map` MUST 使用 QueueTolerance 枚举的 `.value` 作为 key，MUST NOT 使用与枚举值不一致的字符串。tolerance_map MUST 覆盖全部 4 个 QueueTolerance 值（none/low/moderate/high）。

#### Scenario: budget_level 字符串正确归一化
- **WHEN** ConstraintSet.budget_level="medium" 传入 ConstraintSolver
- **THEN** _evaluate_budget() MUST 内部将其映射为整数 2，budget_cost 计算 MUST 使用数值比较而非字符串比较

#### Scenario: queue_tolerance 全枚举覆盖
- **WHEN** 传入任意 QueueTolerance 值（none/low/moderate/high）
- **THEN** tolerance_map MUST 包含该 key 的精确匹配，MUST NOT 依赖 default fallback

#### Scenario: moderate key 正确性
- **WHEN** queue_tolerance="moderate"
- **THEN** tolerance_map MUST 使用 key `"moderate"` 匹配，MUST NOT 使用 `"medium"` 等变体

#### Scenario: none 值的严格阈值
- **WHEN** queue_tolerance="none"
- **THEN** tolerance MUST 为严格值（<= 0.2），表示用户对排队零容忍

### Requirement: 约束松弛策略
当严格约束导致候选路线不足 3 条时，系统 SHALL 自动松弛约束并标记松弛项。松弛优先级：budget → queue → walk → time。QueueTolerance 枚举 MUST 包含 "high" 值，用于完全松弛场景。松弛过程中的 budget_level 和 queue_tolerance 操作 MUST 使用类型安全的归一化映射，禁止字符串算术运算。

#### Scenario: 自动松弛
- **WHEN** 严格约束下可行路线 < 3 条
- **THEN** 系统 MUST 按优先级逐项松弛（每次放宽 20%），直到可行路线 >= 3 条或所有约束已松弛至最大值

#### Scenario: queue_tolerance 松弛到 high
- **WHEN** budget 松弛后仍不足 3 条，需要松弛 queue
- **THEN** 系统 MUST 设置 queue_tolerance=QueueTolerance.HIGH，ConstraintSet 构造 MUST 不抛出 Pydantic ValidationError
