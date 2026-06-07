## MODIFIED Requirements

### Requirement: RouteReplanner 核心逻辑
RouteReplanner SHALL 实现 `replan(context: ReplanContext) -> RoutePlan` 方法。处理流程：1) 验证已完成站点列表与原始路线的一致性；2) 计算剩余可用时间（总时间 - 已用时间）；3) 从已完成站点最后一个的坐标出发，以剩余时间/步行距离为约束，调用 RouteOptimizer 生成后续站点候选；4) 拼接已完成站点 + 新站点；5) 重新计算完整时间线。RouteReplanner 调用 `optimizer.optimize()` MUST 正确解包返回的 3 元组 `(scored_routes, diversity_warning, eliminated_pois)`，MUST NOT 使用 2 变量解包。

#### Scenario: 时间消耗导致后续站点压缩
- **WHEN** 原始路线 4 站，用户在前 2 站多停留了 40 分钟，剩余时间从 120 分钟减至 80 分钟
- **THEN** RouteReplanner MUST 在 80 分钟约束下重新生成后续站点，新站点的 dwell_time 之和 + 步行时间 MUST <= 80 分钟

#### Scenario: 商户关门替换
- **WHEN** replan_reason 为 "venue_closed"，且下一个计划站点被标记为不可用
- **THEN** RouteReplanner MUST 从候选池中排除该站点，并选择同 stop_type 的替代 POI

#### Scenario: optimize() 返回值正确解包
- **WHEN** RouteReplanner 调用 `self._optimizer.optimize(...)`
- **THEN** MUST 解包为 3 个变量 `(scored_routes, diversity_warning, eliminated_pois)`，MUST NOT 解包为 2 个变量，MUST NOT 抛出 ValueError
