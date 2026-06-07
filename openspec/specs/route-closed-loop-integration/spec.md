## ADDED Requirements

### Requirement: Session Header 标准化
系统 SHALL 将前端 `X-Device-ID` header 直接映射为后端 `user_session_id`。`POST /routes/plan` 端点 MUST 从 `X-Device-ID` header 提取 session_id，当 header 缺失时使用 `X-Session-Id` 作为回退。session_id MUST 在整个路线生命周期（plan → feedback → history）中保持一致。

#### Scenario: 前端 Device-ID 作为 session
- **WHEN** 前端发送 `X-Device-ID: device_abc123` 到 `/routes/plan`
- **THEN** 后端 MUST 使用 `device_abc123` 作为 `user_session_id`，route_plan 记录 MUST 关联此 session

#### Scenario: 回退到 X-Session-Id
- **WHEN** 请求不包含 `X-Device-ID` 但包含 `X-Session-Id: session_xyz`
- **THEN** 后端 MUST 使用 `session_xyz` 作为 `user_session_id`

#### Scenario: 两个 header 都缺失
- **WHEN** 请求不包含 `X-Device-ID` 也不包含 `X-Session-Id`
- **THEN** 后端 MUST 生成 UUID 作为 `user_session_id` 并在响应 header 中返回 `X-Session-Id`

### Requirement: Constraints 默认值修复
`POST /routes/plan` 端点 MUST 在请求处理入口处将 `constraints` 字段设为默认 `ConstraintSet()`（当请求体中未提供时）。约束求解器 MUST NOT 接收到 None 类型的 constraints。

#### Scenario: 未提供 constraints
- **WHEN** 请求体中 `constraints` 字段为 null 或缺失
- **THEN** 后端 MUST 使用 `ConstraintSet()` 默认值（time_budget_minutes=120, max_walking_distance_meters=2000, queue_tolerance="moderate", food_preference="optional", pace="relaxed", budget_level="medium"）

#### Scenario: 部分 constraints
- **WHEN** 请求体中 `constraints` 仅包含 `{"time_budget_minutes": 60}`
- **THEN** 后端 MUST 使用提供的值，其余字段使用 `ConstraintSet` 默认值

### Requirement: 高德真实路网时间注入
RouteOptimizer 的 `distance_cost` 和 `time_cost` 评分维度 MUST 使用高德驾车/步行时间 API 的真实数据，而非直线距离估算。当高德 API 不可用时 MUST 回退到 Haversine 直线距离估算。单次路线规划的高德 API 调用 MUST 使用批量请求（一次获取多段路线时间），总调用次数 MUST <= 10。

#### Scenario: 正常路网时间获取
- **WHEN** 候选路线包含 3 个 stop（A→B→C），高德 API 可用
- **THEN** optimizer MUST 调用高德驾车时间 API 获取 A→B 和 B→C 的真实时间，time_cost 维度 MUST 基于真实时间计算

#### Scenario: API 不可用回退
- **WHEN** 高德 API 返回错误或超时
- **THEN** optimizer MUST 回退到 Haversine 距离估算，日志中 MUST 记录 "amap_fallback" 告警

#### Scenario: 批量请求控制
- **WHEN** 生成 100 条候选路线，每条 3-5 个 stop
- **THEN** 高德 API 调用 MUST 通过去重唯一 stop pairs 后批量请求，总调用次数 MUST <= 10

### Requirement: 偏好闭环集成
路线规划管线 MUST 在评分前查询用户偏好画像，将 `preference_fit` 维度的输入从固定值替换为基于用户历史画像的权重。cold-start 用户（无历史事件）MUST 使用全局均值权重。路线完成/放弃事件 MUST 触发偏好画像 EMA 更新。

#### Scenario: 有历史画像用户
- **WHEN** 用户有 20 条历史事件，scene_preferences["park_relax"]=0.8
- **THEN** 包含 park_relax 类型 POI 的路线 MUST 在 preference_fit 维度获得高于均值的评分

#### Scenario: cold-start 用户
- **WHEN** 用户无历史事件
- **THEN** preference_fit 维度 MUST 使用全局均值权重 0.5，不惩罚任何 scene_type

#### Scenario: 路线完成触发画像更新
- **WHEN** 用户完成一条包含 cafe_ambient 类型 POI 的路线
- **THEN** scene_preferences["cafe_ambient"] MUST 通过 EMA 更新（α=0.85, reward=1.2）

### Requirement: UGC poi_id 映射修复
`batch_processor.py` MUST 通过高德 POI 搜索 API 的 `id` 字段建立 `amap_poi_id → internal_poi_id` 映射。名称匹配 MUST NOT 作为唯一映射策略。映射表 MUST 支持增量更新（新 POI 追加，不重建全表）。

#### Scenario: 通过 amap_poi_id 映射
- **WHEN** batch_processor 处理一条包含 `amap_poi_id="B0FFG..."` 的 UGC 记录
- **THEN** MUST 通过映射表查找对应的 internal_poi_id，MUST NOT 使用名称模糊匹配

#### Scenario: 映射缺失处理
- **WHEN** amap_poi_id 在映射表中不存在
- **THEN** MUST 调用高德 POI 详情 API 获取信息并创建新映射，MUST NOT 跳过该记录

#### Scenario: 增量更新
- **WHEN** 新增 100 条 UGC 记录中有 5 个新 amap_poi_id
- **THEN** 映射表 MUST 仅追加 5 条新映射，MUST NOT 重建全表
