## ADDED Requirements

### Requirement: RouteMemory 数据模型
系统 SHALL 定义 `RouteMemory` 数据模型，包含以下字段：user_id（str）、route_id（str）、emotion（str）、goal（str）、scene（str）、route_features（dict）、generated_at（datetime）、accepted_at（datetime 或 None）、started_at（datetime 或 None）、completed_at（datetime 或 None）、abandoned_at（datetime 或 None）、feedback_score（float 或 None）、travel_time（int 或 None，分钟）、stay_duration（int 或 None，分钟）、completion_rate（float，0~1）。

#### Scenario: 完整生命周期
- **WHEN** 用户查看路线后接受、开始、完成
- **THEN** RouteMemory MUST 包含 generated_at、accepted_at、started_at、completed_at，abandoned_at MUST 为 None

#### Scenario: 中途放弃
- **WHEN** 用户开始路线后中途放弃
- **THEN** RouteMemory MUST 包含 started_at 和 abandoned_at，completed_at MUST 为 None，completion_rate MUST < 1.0

### Requirement: RouteMemory 派生聚合
RouteMemoryService SHALL 提供 `materialize(user_id, route_id) -> RouteMemory` 方法，从 route_events 表实时聚合生成 RouteMemory，不新建独立存储。

#### Scenario: 从事件聚合
- **WHEN** route_events 表包含某路线的 route_view、route_select、route_start、poi_arrive×2、route_complete 事件
- **THEN** materialize() MUST 返回完整 RouteMemory，completion_rate = 2/总POI数

#### Scenario: 无事件
- **WHEN** route_events 表无该路线记录
- **THEN** materialize() MUST 返回 None，不得抛出异常

### Requirement: RouteMemory 批量查询
RouteMemoryService SHALL 提供 `list_memories(user_id, limit=50) -> list[RouteMemory]` 方法，返回用户最近的路线记忆列表。

#### Scenario: 正常查询
- **WHEN** 用户有 30 条路线记录
- **THEN** list_memories(user_id, limit=50) MUST 返回 30 条 RouteMemory

#### Scenario: 空历史
- **WHEN** 用户无路线记录
- **THEN** list_memories() MUST 返回空列表

### Requirement: 路线特征提取
RouteMemory 的 route_features MUST 从 RouteOptimizer 的输出中提取，包含：scene_types（list[str]）、stop_count（int）、total_distance_meters（int）、estimated_minutes（int）、strategy_label（str）、route_score（float）。

#### Scenario: 特征完整性
- **WHEN** RouteOptimizer 生成一条路线
- **THEN** route_features MUST 包含 scene_types、stop_count、total_distance_meters、estimated_minutes、strategy_label、route_score

### Requirement: 时间线计算
RouteMemory 的 travel_time 和 stay_duration MUST 从事件时间戳计算：travel_time = completed_at - started_at（分钟），stay_duration = 所有 poi_arrive 事件的 metadata.dwell_minutes 之和。

#### Scenario: travel_time 计算
- **WHEN** started_at=14:00, completed_at=16:30
- **THEN** travel_time MUST = 150（分钟）

#### Scenario: stay_duration 计算
- **WHEN** 路线有 3 个 poi_arrive 事件，dwell_minutes 分别为 30、45、20
- **THEN** stay_duration MUST = 95（分钟）
