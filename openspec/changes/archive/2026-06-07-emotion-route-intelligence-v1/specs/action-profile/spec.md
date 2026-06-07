## ADDED Requirements

### Requirement: ActionArchetype 枚举
系统 SHALL 定义 `ActionArchetype` 枚举，包含四种用户类型：LOW_ACTION（低行动用户）、HESITANT（犹豫用户）、EXPLORER（探索用户）、EXECUTOR（执行型用户）。

#### Scenario: 枚举值
- **WHEN** 系统定义 ActionArchetype
- **THEN** MUST 包含 LOW_ACTION、HESITANT、EXPLORER、EXECUTOR 四个值

### Requirement: ActionProfile 数据模型
系统 SHALL 定义 `ActionProfile`，包含：user_id（str）、archetype（ActionArchetype）、accept_rate（float）、start_rate（float）、completion_rate（float）、total_routes_viewed（int）、total_routes_accepted（int）、total_routes_completed（int）、behavior_pattern（BehaviorPattern）、classified_at（datetime）。

#### Scenario: 模型字段完整性
- **WHEN** 生成 ActionProfile
- **THEN** MUST 包含全部字段

### Requirement: ActionProfile 分类规则
系统 SHALL 基于 accept_rate 和 completion_rate 将用户分类：
- accept_rate < 0.3 且 completion_rate < 0.5 → LOW_ACTION
- accept_rate 在 [0.3, 0.6] → HESITANT
- accept_rate > 0.6 且 completion_rate < 0.6 → EXPLORER
- accept_rate > 0.6 且 completion_rate >= 0.6 → EXECUTOR

#### Scenario: 低行动用户
- **WHEN** accept_rate=0.2, completion_rate=0.3
- **THEN** archetype MUST = LOW_ACTION

#### Scenario: 犹豫用户
- **WHEN** accept_rate=0.45, completion_rate=0.7
- **THEN** archetype MUST = HESITANT

#### Scenario: 探索用户
- **WHEN** accept_rate=0.8, completion_rate=0.4
- **THEN** archetype MUST = EXPLORER

#### Scenario: 执行型用户
- **WHEN** accept_rate=0.9, completion_rate=0.85
- **THEN** archetype MUST = EXECUTOR

### Requirement: 冷启动分类
当用户无历史数据（total_routes_viewed = 0）时，系统 MUST 将用户归类为 HESITANT。

#### Scenario: 新用户
- **WHEN** 用户无任何路线记录
- **THEN** archetype MUST = HESITANT

### Requirement: ActionProfileClassifier 接口
系统 SHALL 提供 `classify(pattern: BehaviorPattern) -> ActionArchetype` 方法。

#### Scenario: 正常分类
- **WHEN** 输入包含 accept_rate=0.7, completion_rate=0.8, total_routes_viewed=15
- **THEN** classify() MUST 返回 EXECUTOR

#### Scenario: 边界值 - 恰好 0.6
- **WHEN** accept_rate=0.6, completion_rate=0.6
- **THEN** archetype MUST = EXECUTOR（accept_rate > 0.6 不满足，但 completion_rate >= 0.6 满足 → 需要精确定义边界行为）

#### Scenario: 边界值 - accept_rate=0.6, completion_rate<0.6
- **WHEN** accept_rate=0.6, completion_rate=0.5
- **THEN** archetype MUST = HESITANT（accept_rate 不满足 > 0.6，落入 [0.3, 0.6] 区间）

### Requirement: 推荐策略适配
不同 ActionArchetype MUST 影响 DeparturePredictor 的因子权重调整：
- LOW_ACTION：提高 emotion_scene_match 权重（推荐更贴合情绪的路线）
- HESITANT：降低 route_complexity_factor 阈值（推荐更简单的路线）
- EXPLORER：提高 novelty 权重
- EXECUTOR：保持默认权重

#### Scenario: 低行动用户推荐调整
- **WHEN** 用户 archetype = LOW_ACTION
- **THEN** DeparturePredictor MUST 提高 emotion_scene_match 权重至 0.35（从 0.25）

#### Scenario: 犹豫用户路线简化
- **WHEN** 用户 archetype = HESITANT
- **THEN** route_complexity_factor 对 4 个 POI 的路线 MUST 使用 0.6（从 0.8），倾向推荐 2-3 个 POI 的简单路线
