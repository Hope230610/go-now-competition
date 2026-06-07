## Why

当前路线规划系统的核心瓶颈不是"能不能生成路线"，而是"路线是否像AI规划的"。具体表现为：POI数据依赖预置种子（无实时检索）、UGC评价完全未利用、用户偏好无法沉淀学习、反馈闭环断裂（/feedback端点不持久化）。这导致推荐结果缺乏可信度和个性化差异，用户不会真正依赖系统做决策。

任务目标要求"结合点评POI数据、UGC智慧和用户个性偏好，自动生成可直接执行的个性化路线方案"。当前系统在情绪理解和场景推理层已达95%，但路线引擎层（POI获取、约束求解、优化、反馈）仅约20-60%，形成明显的能力断层。

## What Changes

- **新增 Emotion Route Graph**：建立 情绪→恢复目标→场景→地点标签 的关系图谱，替代当前 RoutePlanner 直接查 POI 的扁平模式
- **新增 UGC Intelligence Layer**：将用户评论转化为结构化特征向量（quiet_score/crowd_score/wait_risk等），参与路线评分
- **升级 Real-Time POI Universe**：CandidateRetriever 从仅查预置 place_scenes 表，升级为 预置数据 + 高德实时搜索 + UGC标签 的统一 POI 池
- **新增 Constraint Solver**：独立计算时间/交通/预算/排队成本，替代 route_builder 中的简单预算过滤
- **替换 Route Builder → Route Optimizer**：从贪心3条路线升级为 生成100条候选→评分→Top10→LLM叙事→Top3 的流水线
- **打通 Feedback Loop**：建 route_events 表，持久化路线选择/到达/退出信号
- **新增 Preference Learning**：基于反馈事件构建 User Preference Profile，影响下次路线评分权重

## Capabilities

### New Capabilities

- `emotion-route-graph`: 情绪→恢复目标→场景→地点标签关系图谱，作为路线规划的第一步查询层
- `ugc-intelligence`: UGC评论特征抽取与结构化，为POI生成氛围/排队/人群适配等维度的特征向量
- `real-time-poi-universe`: 统一POI数据池，融合预置种子、高德实时搜索、UGC标签、用户反馈标签
- `constraint-solver`: 独立约束求解器，计算时间/交通/预算/排队等多维成本
- `route-optimizer`: 路线优化器，替代贪心RouteBuilder，实现生成→评分→筛选→叙事的流水线
- `route-feedback-engine`: 路线反馈事件引擎，持久化用户行为信号（查看/选择/到达/完成/退出）
- `preference-learning`: 基于反馈事件的用户偏好学习，构建长期偏好画像影响路线评分

### Modified Capabilities

- `route-planning`: 路线规划主流程从当前的"情绪→场景→POI→路线"升级为完整的7模块管线
- `route-scoring`: 评分维度从8维升级为含ugc_fit和preference_fit的新权重体系
- `route-ui`: 前端新增路线对比视图（3条路线策略差异可视化）和路线地图展示

## Impact

**新增代码模块（7个）：**
- `backend/app/domain/emotion_graph/` — Emotion Route Graph 领域模型
- `backend/app/services/ugc/` — UGC Intelligence 层
- `backend/app/services/poi_universe/` — 统一POI数据池
- `backend/app/services/route_solver/` — 约束求解器
- `backend/app/services/route_optimizer/` — 路线优化器
- `backend/app/services/feedback/` — 反馈事件引擎
- `backend/app/services/preference_learning/` — 偏好学习

**新增数据库表：**
- `route_events` — 路线行为事件表
- `ugc_features` — POI UGC特征向量表（或作为 places 表扩展列）
- `user_preference_profiles` — 用户偏好画像表

**新增API端点：**
- `POST /routes/generate` — 新版路线生成（替代当前 /routes/plan 的未来方向）
- `GET /routes/history` — 路线历史
- `GET /routes/profile` — 用户偏好画像

**外部依赖：**
- 高德API（已有 `poi_client.py`，需扩展评论接口）
- Gemini API（已有集成，UGC抽取复用）

**治理影响：** 不修改现有 Emotion Engine 核心逻辑，不修改 Recommendation Engine，不引入新框架（LangGraph/Agent Framework/向量库/微服务/消息队列）。所有新增模块通过 SQLAlchemy 访问 PostgreSQL，通过 FastAPI 路由暴露。
