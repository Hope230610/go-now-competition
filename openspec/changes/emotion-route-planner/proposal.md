## Why

当前推荐引擎输出单个 POI，用户需要自行决定"去完这个地点之后做什么"。这在情绪低落或决策疲劳时反而增加压力——用户要的不是"一个地点"，而是"一条符合当前状态的路线"。Emotion Route Planner 将推荐能力从"单点推荐"升级为"路线推荐"，让用户获得一条 2~4 个 POI 组成的情绪恢复路线，降低决策负担，推动"情绪→行动"闭环。

## What Changes

- **新增路线规划能力层**：在 Emotion Analysis → Scenario Recommendation 之后，新增 Route Composition、Route Scoring、Route Explanation 三个步骤
- **新增路线数据结构**：RoutePlan、RouteStop、RouteLeg、ConstraintSet、RouteScore 等结构化对象
- **新增路线 API**：POST /api/v1/routes/plan 和 POST /api/v1/routes/adjust
- **新增路线 UI**：Emotion Route Result 展示路线卡片、时间轴、停留时长、推荐理由
- **扩展现有推荐流程**：从输出单个 Recommendation 变为可输出 RoutePlan（由多个 Recommendation 组成）
- **新增路线评分引擎**：基于 Emotion Fit、Distance Cost、Time Cost、Crowd Risk、Recovery Value 等维度的加权评分
- **新增意图约束解析**：从用户自然语言中提取时间约束、步行偏好、饮食偏好、排队容忍度等结构化约束

## Capabilities

### New Capabilities

- `route-planning`: 路线规划核心能力——从情绪状态出发，组合多个 POI 形成情绪恢复路线，包含意图解析、约束提取、候选 POI 检索、路线组合、评分、叙事生成完整链路
- `route-scoring`: 路线评分引擎——基于 Emotion Fit、Distance Cost、Time Cost、Crowd Risk、Preference Match、Novelty、Recovery Value 七维度加权评分，支持动态调整
- `route-api`: 路线 API 接口——提供路线规划和动态调整的 REST API，定义请求/响应结构和错误处理
- `route-ui`: 路线结果展示——路线卡片、时间轴、停留时长、推荐理由、风险提示、动态调整按钮的前端页面

### Modified Capabilities

- `recommendation-feedback`: 扩展反馈信号类型，新增路线级别的 ARRIVED/ABANDONED 反馈收集
- `scene-place-matching`: 扩展场景匹配能力，支持为同一场景返回多个候选 POI 用于路线组合

## Impact

- **后端新增模块**：`backend/app/services/route_planner/`（意图解析、约束提取、路线组合、评分、叙事生成）
- **API 新增端点**：`/api/v1/routes/plan`、`/api/v1/routes/adjust`
- **数据库**：无新表，复用现有 POI 和场景数据
- **前端新增页面**：Emotion Route Result Page
- **依赖**：无新增外部依赖，复用现有 Gemini API 和高德地图 API
- **治理影响**：路线规划能力作为 Recommendation Engine 的增强，不引入新的治理边界，遵循现有 runtime governance 架构
