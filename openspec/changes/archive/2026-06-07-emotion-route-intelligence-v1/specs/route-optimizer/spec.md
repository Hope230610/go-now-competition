## MODIFIED Requirements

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
