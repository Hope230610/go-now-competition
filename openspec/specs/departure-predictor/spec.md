## ADDED Requirements

### Requirement: DeparturePredictor 抽象接口
系统 SHALL 定义 `DeparturePredictor` 抽象基类，包含 `predict(context: PredictionContext) -> float` 方法，返回值范围 0~1。实现类 MUST 通过 Strategy Pattern 注入。

#### Scenario: 接口定义
- **WHEN** 系统初始化 DeparturePredictor
- **THEN** MUST 使用抽象基类，不得硬编码具体实现类

#### Scenario: 返回值范围
- **WHEN** 调用 predict() 方法
- **THEN** 返回值 MUST 在 [0.0, 1.0] 范围内，超出时 MUST clamp

### Requirement: PredictionContext 数据模型
系统 SHALL 定义 `PredictionContext`，包含：emotion（str）、goal（str）、scene（str）、route_features（dict）、user_preferences（dict）、historical_behavior（ActionProfile 或 None）、time_of_day（datetime）、weather（str 或 None）。

#### Scenario: 完整上下文
- **WHEN** 用户请求路线推荐
- **THEN** PredictionContext MUST 包含当前情绪、目标、场景、路线特征、用户偏好、历史行为、当前时间

#### Scenario: 缺失字段降级
- **WHEN** weather 或 historical_behavior 为 None
- **THEN** 系统 MUST 使用默认值（weather=None → 0.7，historical_behavior=None → accept_rate=0.5）

### Requirement: RuleBasedPredictor 规则模型
系统 SHALL 实现 `RuleBasedPredictor`，基于五因子加权计算出门概率：user_accept_rate(0.35)、emotion_scene_match(0.25)、time_fitness(0.20)、weather_factor(0.10)、route_complexity_factor(0.10)。

#### Scenario: 高接受率用户 + 晴天 + 工作时间
- **WHEN** user_accept_rate=0.8, emotion_scene_match=0.9, time_fitness=1.0, weather_factor=1.0, route_complexity_factor=1.0
- **THEN** departure_probability MUST = 0.8×0.35 + 0.9×0.25 + 1.0×0.20 + 1.0×0.10 + 1.0×0.10 = 0.855

#### Scenario: 新用户冷启动
- **WHEN** 用户无历史行为（user_accept_rate 使用默认值 0.5）
- **THEN** departure_probability MUST 基于默认值计算，不得抛出异常

#### Scenario: 深夜 + 雨天
- **WHEN** time_fitness=0.4（21:00-9:00）, weather_factor=0.2（大雨）
- **THEN** departure_probability MUST 显著低于日间晴天场景

### Requirement: 时间适宜度因子
系统 SHALL 根据当前时间计算 time_fitness：9:00-18:00 → 1.0，18:00-21:00 → 0.8，21:00-9:00 → 0.4。

#### Scenario: 上午出行
- **WHEN** 当前时间为 10:30
- **THEN** time_fitness MUST = 1.0

#### Scenario: 晚间出行
- **WHEN** 当前时间为 19:00
- **THEN** time_fitness MUST = 0.8

#### Scenario: 深夜出行
- **WHEN** 当前时间为 23:00
- **THEN** time_fitness MUST = 0.4

### Requirement: 天气因子
系统 SHALL 根据天气状况计算 weather_factor：晴天 → 1.0，多云 → 0.8，小雨 → 0.5，大雨 → 0.2，未知 → 0.7。

#### Scenario: 晴天
- **WHEN** weather="sunny"
- **THEN** weather_factor MUST = 1.0

#### Scenario: 大雨
- **WHEN** weather="heavy_rain"
- **THEN** weather_factor MUST = 0.2

#### Scenario: 未知天气
- **WHEN** weather=None
- **THEN** weather_factor MUST = 0.7

### Requirement: 路线复杂度因子
系统 SHALL 根据路线 POI 数量计算 route_complexity_factor：2-3 个 POI → 1.0，4 个 → 0.8，5+ 个 → 0.6。

#### Scenario: 简单路线
- **WHEN** 路线含 2 个 POI
- **THEN** route_complexity_factor MUST = 1.0

#### Scenario: 复杂路线
- **WHEN** 路线含 5 个 POI
- **THEN** route_complexity_factor MUST = 0.6

### Requirement: Feature Flag 控制
DeparturePredictor MUST 受 `ACTION_INTELLIGENCE_ENABLED` Feature Flag 控制。当 Flag 关闭时，predict() MUST 返回固定值 0.5（中性，不影响排序）。

#### Scenario: Flag 关闭
- **WHEN** ACTION_INTELLIGENCE_ENABLED=False
- **THEN** predict() MUST 返回 0.5，不得执行任何规则计算

#### Scenario: Flag 开启
- **WHEN** ACTION_INTELLIGENCE_ENABLED=True
- **THEN** predict() MUST 执行完整规则计算并返回实际预测值
