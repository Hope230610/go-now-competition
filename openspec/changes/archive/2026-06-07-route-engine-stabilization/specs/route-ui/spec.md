## ADDED Requirements

### Requirement: 前端 Replan 交互入口
RouteResult 页面 SHALL 提供"重新规划"按钮，允许用户在行程中触发路线重新规划。按钮 MUST 仅在已有有效路线结果时显示。点击后 MUST 调用 `POST /routes/replan` 接口，传入当前路线 ID、已完成站点列表和更新后的约束条件。

#### Scenario: Replan 按钮可见性
- **WHEN** 用户查看有有效路线结果的 RouteResult 页面
- **THEN** "重新规划" 按钮 MUST 在路线卡片区域可见

#### Scenario: Replan 触发请求
- **WHEN** 用户点击"重新规划"按钮
- **THEN** 前端 MUST 调用 `POST /routes/replan`，请求体 MUST 包含 `original_route_id`、`completed_poi_ids`（已访问站点 ID 列表）、`replan_reason`

#### Scenario: Replan 加载状态
- **WHEN** replan 请求正在处理中
- **THEN** 按钮 MUST 显示加载状态，MUST 不允许重复点击

#### Scenario: Replan 成功更新
- **WHEN** replan 接口返回新路线
- **THEN** 页面 MUST 用新路线数据替换当前路线展示，MUST 显示更新后的时间线和站点列表

#### Scenario: Replan 失败处理
- **WHEN** replan 接口返回错误
- **THEN** 页面 MUST 显示友好的错误提示，保留原始路线不变
