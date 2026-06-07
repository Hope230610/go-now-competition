## ADDED Requirements

### Requirement: 候选路线生成
RouteOptimizer SHALL 从 CandidatePool 中组合生成候选路线。生成策略：从每个 stop_type 分组中选 1-2 个候选，组合生成最多 100 条候选路线。每条路线 MUST 包含 3-5 个 stop。optimize() 方法 MUST 内部捕获所有异常并返回空列表，禁止异常传播到调用方。

#### Scenario: 标准生成
- **WHEN** CandidatePool 包含 3 个 stop_type 分组，每组 5 个候选
- **THEN** 系统 MUST 生成 >= 30 条候选路线（每组选1个的笛卡尔积），上限 100 条

#### Scenario: 候选不足
- **WHEN** 某 stop_type 分组仅有 1 个候选
- **THEN** 系统 MUST 仍正常生成路线，该 stop_type 固定使用唯一候选

#### Scenario: 路线长度约束
- **WHEN** 生成候选路线
- **THEN** 每条路线 MUST 包含 >= 3 个且 <= 5 个 stop，低于 3 个 stop 的组合 MUST 被丢弃

#### Scenario: 异常安全
- **WHEN** optimize() 内部任何步骤抛出异常（如 ConstraintSolver TypeError、评分除零、空候选列表）
- **THEN** optimize() MUST catch 该异常、记录日志、返回空列表，MUST NOT 向调用方传播异常

#### Scenario: 所有调用点 3 元组解包
- **WHEN** 任何模块调用 `optimizer.optimize(...)`
- **THEN** 返回值 MUST 解包为 3 个变量，2 变量解包 MUST NOT 存在于代码库中

### Requirement: 多策略评分排序
RouteOptimizer MUST 使用新评分公式：`score = emotion_fit * 0.20 + preference_fit * 0.15 + ugc_fit * 0.10 + distance_cost * 0.10 + time_cost * 0.08 + novelty * 0.07 + crowd_risk * 0.10 + recovery_value * 0.20`。`distance_cost` 和 `time_cost` 维度 MUST 优先使用高德驾行/步行时间 API 的真实路网时间数据。当高德 API 不可用时 MUST 回退到 Haversine 直线距离估算。对候选路线评分后取 Top 10。

#### Scenario: 评分排序
- **WHEN** 生成 100 条候选路线
- **THEN** 系统 MUST 对每条路线计算综合评分，按降序排列，返回 Top 10

#### Scenario: 真实路网时间评分
- **WHEN** 路线 A 的高德真实总时间为 90 分钟，路线 B 为 120 分钟，约束 time_budget=100 分钟
- **THEN** 路线 A 的 time_cost 维度 MUST 显著高于路线 B（差距 >= 0.15）

#### Scenario: ugc_fit 纳入评分
- **WHEN** 路线 A 的 POI 全部有 UGC 数据（wait_risk 均 < 0.3），路线 B 无 UGC 数据
- **THEN** 路线 A 的 ugc_fit 维度 MUST 显著高于路线 B（差距 >= 0.1）

#### Scenario: preference_fit 基于偏好画像
- **WHEN** 用户有偏好画像（history 中 park 类型偏好 = 0.8）
- **THEN** 包含 park 类型 POI 的路线 MUST 在 preference_fit 维度获得加分

#### Scenario: API 回退不影响评分流程
- **WHEN** 高德路网时间 API 不可用
- **THEN** 评分 MUST 继续使用 Haversine 估算，MUST NOT 因 API 失败中断评分流程

### Requirement: LLM 叙事生成与最终筛选
RouteOptimizer MUST 对 Top 10 路线调用 LLM 生成恢复叙事，然后基于叙事质量和评分综合选出 Top 3 返回。

#### Scenario: Top 3 输出
- **WHEN** Top 10 路线均已评分并生成叙事
- **THEN** 系统 MUST 返回 Top 3 路线，每条包含完整的 stops、score、narrative、timeline

#### Scenario: LLM 失败回退
- **WHEN** LLM 叙事生成失败
- **THEN** 系统 MUST 使用现有 recovery_narratives.py 的模板叙事作为回退，不得因叙事失败而减少返回路线数

### Requirement: 多样性保证
Top 3 路线 MUST 体现策略差异：至少 2 条路线的 Top 1 stop_type 不同。

#### Scenario: 策略多样性
- **WHEN** 生成 Top 3
- **THEN** 路线 1 和路线 2 的第一个 stop 的 stop_type MUST 不同（如路线 1 以 "rest" 开始，路线 2 以 "walk" 开始）

#### Scenario: 候选同质化时的回退
- **WHEN** 所有候选路线的 stop_type 高度同质（Top 10 中 80% 以上相同）
- **THEN** 系统 MUST 在返回结果中标记 "diversity_warning": true

### Requirement: FinalScore 计算公式
RouteOptimizer 的 ScoredRoute MUST 新增 departure_probability（float, 0~1）和 final_score（float, 0~1）字段。final_score = route_score × quality_weight + departure_probability × departure_weight。默认 quality_weight=0.6, departure_weight=0.4。当 ACTION_INTELLIGENCE_ENABLED=False 时，final_score = route_score。

#### Scenario: FinalScore 计算
- **WHEN** route_score=0.85, departure_probability=0.6, quality_weight=0.6, departure_weight=0.4
- **THEN** final_score MUST = 0.85 × 0.6 + 0.6 × 0.4 = 0.75

#### Scenario: Feature Flag 关闭
- **WHEN** ACTION_INTELLIGENCE_ENABLED=False, route_score=0.85
- **THEN** final_score MUST = 0.85（等于 route_score）

#### Scenario: 权重可配置
- **WHEN** quality_weight=0.7, departure_weight=0.3
- **THEN** final_score MUST = route_score × 0.7 + departure_probability × 0.3

### Requirement: 路线排序使用 FinalScore
RouteOptimizer 的 Top-3 选择 MUST 基于 final_score 排序，而非 route_score。

#### Scenario: 出门概率影响排序
- **WHEN** 路线 A route_score=0.9, departure_probability=0.3；路线 B route_score=0.8, departure_probability=0.8
- **THEN** 路线 B 的 final_score = 0.8×0.6 + 0.8×0.4 = 0.80，路线 A 的 final_score = 0.9×0.6 + 0.3×0.4 = 0.66，路线 B MUST 排在路线 A 前面

#### Scenario: 高质量路线仍有机会
- **WHEN** 路线 A route_score=0.95, departure_probability=0.4；路线 B route_score=0.7, departure_probability=0.9
- **THEN** 路线 A final_score = 0.95×0.6 + 0.4×0.4 = 0.73，路线 B final_score = 0.7×0.6 + 0.9×0.4 = 0.78，路线 B 排在前面

### Requirement: RouteOptimizationConfig 配置模型
系统 SHALL 定义 `RouteOptimizationConfig` Pydantic 模型，包含：quality_weight（float, 默认 0.6）、departure_weight（float, 默认 0.4）、action_intelligence_enabled（bool, 默认 False）。

#### Scenario: 默认配置
- **WHEN** 未提供配置
- **THEN** quality_weight MUST = 0.6, departure_weight MUST = 0.4, action_intelligence_enabled MUST = False

#### Scenario: 权重之和校验
- **WHEN** quality_weight + departure_weight != 1.0
- **THEN** 系统 MUST 抛出验证错误

### Requirement: ScoredRoute 响应扩展
ScoredRoute 的响应 MUST 包含 departure_probability 和 final_score 字段，供前端展示。

#### Scenario: 响应字段
- **WHEN** API 返回路线结果
- **THEN** 每条路线 MUST 包含 route_score、departure_probability、final_score 三个评分字段
