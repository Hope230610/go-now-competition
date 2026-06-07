## Requirements

### Requirement: Route Replanning API
系统 SHALL 提供 `POST /routes/replan` 端点，接受当前路线信息、已完成站点列表、更新后的约束条件，返回重新规划的路线。请求 MUST 包含：`original_route_id`（原始路线 ID）、`completed_poi_ids`（已完成站点 ID 列表）、`updated_constraints`（可选，更新后的约束）、`replan_reason`（触发原因：time_delay/preference_change/weather/venue_closed/other）。

#### Scenario: 正常重规划
- **WHEN** 用户完成了 2 个站点（共 4 站），请求 replan 且 updated_constraints 中 time_budget 减少 30 分钟
- **THEN** 系统 MUST 返回新路线，前 2 站与原始路线一致，后 2 站被重新规划以适应新的时间约束

#### Scenario: 全部站点已完成
- **WHEN** completed_poi_ids 包含原始路线的所有站点
- **THEN** 系统 MUST 返回 400 错误，提示"路线已全部完成，无需重规划"

#### Scenario: 无已完成站点
- **WHEN** completed_poi_ids 为空
- **THEN** 系统 MUST 行为等同于完整的 route planning（使用 updated_constraints 作为新约束）

#### Scenario: 无效的原始路线
- **WHEN** original_route_id 在 route_events 表中无记录
- **THEN** 系统 MUST 返回 404 错误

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

#### Scenario: 用户偏好变更
- **WHEN** replan_reason 为 "preference_change"，updated_constraints 包含 food_required=true（原路线无餐饮）
- **THEN** RouteReplanner MUST 在后续站点中插入一个餐饮类 stop_type

### Requirement: Replan 上下文恢复
RouteReplanner SHALL 从 route_events 表中恢复原始路线的完整上下文，包括：已选路线的 POI 列表、每站到达/离开时间、用户偏好画像。恢复 MUST 不依赖前端状态传递。

#### Scenario: 从事件流重建路线
- **WHEN** replan 请求携带 original_route_id
- **THEN** 系统 MUST 从 route_events 表查询该 route_id 的所有事件，重建已完成站点的时间线

#### Scenario: poi_arrive 缺失
- **WHEN** 用户跳过了路线中的第 2 站（无 poi_arrive 事件），直接到达第 3 站
- **THEN** 系统 MUST 将第 2 站视为"跳过"，已完成站点为 [第1站, 第3站]，后续站点从第 3 站坐标开始规划

### Requirement: Replan 时间线重算
RouteReplanner SHALL 对拼接后的完整路线重新计算 Timeline，包括：每站到达时间、停留时间、离站时间、步行距离、步行时长。已完成站点的时间 MUST 保持原始值不变。

#### Scenario: 已完成站点时间锁定
- **WHEN** 用户在站点 A 的实际到达时间为 14:00，离开时间为 14:35
- **THEN** 新路线的 Timeline 中站点 A 的 arrival_time MUST 为 14:00，leave_time MUST 为 14:35，不可被修改

#### Scenario: 新站点时间连续性
- **WHEN** 最后一个已完成站点的 leave_time 为 14:35，步行到下一个新站点需要 10 分钟
- **THEN** 新站点的 arrival_time MUST 为 14:45

### Requirement: Replan 约束松弛
当更新后的约束导致后续站点候选不足 2 个时，RouteReplanner SHALL 复用 ConstraintSolver 的渐进松弛策略（budget → queue → walk → time），并在响应中标记松弛项。

#### Scenario: 时间约束过紧
- **WHEN** 剩余时间仅 20 分钟，且约束要求至少 2 个后续站点
- **THEN** 系统 MUST 松弛时间约束 20%，并在 response 的 adjustments_applied 中标记 "time_relaxed"

#### Scenario: 松弛后仍不足
- **WHEN** 所有维度松弛后仍不足 1 个候选站点
- **THEN** 系统 MUST 返回仅包含已完成站点的路线，并在 response 中标记 replan_status="partial"
