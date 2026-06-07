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
ConstraintSolver MUST 计算以下维度：time_cost（总时间含步行+停留）、walk_cost（总步行距离）、budget_cost（总消费估算）、queue_cost（基于 UGC wait_risk 的排队风险）。budget_level 参数 MUST 接受字符串值 "low"/"medium"/"high" 并在内部归一化为整数 1/2/3 进行算术运算。禁止在任何代码路径对 budget_level 执行字符串与整数的混合比较。queue_cost 的 `tolerance_map` MUST 使用 QueueTolerance 枚举的 `.value` 作为 key，MUST NOT 使用与枚举值不一致的字符串。tolerance_map MUST 覆盖全部 4 个 QueueTolerance 值（none/low/moderate/high）。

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

#### Scenario: 自动松弛 budget_level 安全递增
- **WHEN** 严格约束下可行路线 < 3 条，当前 budget_level="low"
- **THEN** 系统 MUST 归一化为整数 1，递增为 2，映射回 "medium"，ConstraintSet 构造 MUST 不抛出 TypeError

#### Scenario: queue_tolerance 松弛到 high
- **WHEN** budget 松弛后仍不足 3 条，需要松弛 queue
- **THEN** 系统 MUST 设置 queue_tolerance=QueueTolerance.HIGH，ConstraintSet 构造 MUST 不抛出 Pydantic ValidationError

#### Scenario: 松弛标记
- **WHEN** 某条路线因约束松弛而通过
- **THEN** ConstraintResult.violations MUST 包含松弛的约束项及其松弛幅度

### Requirement: 预候选检索过滤（营业时间与天气适配）
系统 SHALL 在 `CandidateRetriever.retrieve_candidates()` 中执行预候选检索过滤，在候选 POI 进入约束求解之前进行营业时间硬过滤和天气适配软过滤。`RoutePlanRequest` MUST 新增 `departure_time: datetime | None` 和 `weather: str | None` 字段。

#### Scenario: 已关门 POI 被排除
- **WHEN** `Place.open_hours={"mon": "09:00-18:00"}`，`departure_time` 为周一 22:00
- **THEN** 该 POI MUST 被排除在候选池之外（硬过滤）

#### Scenario: 即将关门标记
- **WHEN** `Place.open_hours={"mon": "09:00-18:00"}`，预期到达时间为 17:40
- **THEN** 该 POI MUST 标记 `closing_soon=true`（软标记，不排除但降低权重）

#### Scenario: 全天营业或无营业时间
- **WHEN** `Place.open_hours` 为 null 或空
- **THEN** 该 POI MUST 不被营业时间过滤排除（假设全天营业）

#### Scenario: 雨天户外场景衰减
- **WHEN** `weather=rainy`，`Scene.weather_suitability=["sunny"]`
- **THEN** 该场景匹配分 MUST 乘以 0.3 衰减系数（软过滤，不排除）

#### Scenario: 天气适配场景不衰减
- **WHEN** `weather=rainy`，`Scene.weather_suitability=["any"]`
- **THEN** 该场景 MUST 不受衰减影响

#### Scenario: departure_time 缺省
- **WHEN** `RoutePlanRequest.departure_time=None`
- **THEN** 系统 MUST 使用 `datetime.now()` 作为出发时间

**Invariants**：
- 营业时间过滤是硬过滤（已关门 POI 不进入候选池）
- 天气适配是软过滤（衰减不排除，避免恶劣天气下无推荐）
- `open_hours` JSONB 格式为 `{"mon": "09:00-22:00", "tue": "09:00-22:00", ...}`
- 天气值域为 `sunny/cloudy/rainy/hot/cold`
