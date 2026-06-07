## Context

Go Now 是一个AI情绪化出行决策助手，核心目标是帮助用户从情绪状态走向行动状态。当前系统已完成：

- **Emotion Layer（95%）**：情绪识别、RecoveryGoal、RecoverySequence、SceneProfile 等领域模型完整
- **Scene Reasoning（85%）**：场景分类、emotion-scene 匹配、category-affordance 映射
- **Route Engine（60%）**：RecoveryRouteGenerator 管线可运行，但依赖预置种子数据，贪心路线生成，无反馈闭环
- **POI 层（10%）**：有 AmapClient 和 ScenePlaceMatcher，但路线规划不走实时搜索
- **反馈层（20%）**：API端点存在但不持久化

关键约束：不重构现有 Emotion Engine，不修改 Recommendation Engine 核心逻辑，禁止引入 LangGraph/Agent Framework/向量库/微服务/消息队列。允许：FastAPI、PostgreSQL、SQLAlchemy、Redis（预留）、高德API、Gemini。

## Goals / Non-Goals

**Goals:**
- 建立从情绪到可执行路线的完整管线，替代当前"AI生成"感的推荐
- POI数据从预置种子扩展为实时检索+UGC富化的统一池
- 路线生成从贪心3条升级为生成-评分-筛选-叙事的优化流水线
- 打通反馈闭环，让路线质量可迭代
- 用户偏好可学习，影响后续路线评分

**Non-Goals:**
- 社交功能、聊天、长期记忆Agent、旅行攻略社区
- 向量相似度搜索（用SQL + LLM替代）
- 实时多人协同路线编辑
- 微服务拆分（保持单体FastAPI）

## Decisions

### D1: Emotion Route Graph 存储方案

**选择：** 内存数据结构（Python dict/frozen dataclass），非数据库表

**理由：** Emotion Route Graph 是静态关系映射（情绪→目标→场景→标签），数据量小（~50个节点），变更频率低（按版本迭代）。现有 `recovery_goal.py` 和 `scene_profile.py` 已有类似结构，扩展为图模型即可。数据库表引入不必要的查询开销和迁移复杂度。

**替代方案：** PostgreSQL 关系表 — 过度工程化，静态数据无需持久化查询。

### D2: UGC Intelligence 处理策略

**选择：** LLM抽取 + 结构化缓存

**流程：** 首次遇到新POI时，用 Gemini 从评论文本抽取 UGC Feature Vector（quiet_score/crowd_score/wait_risk等6维），结果缓存到 `ugc_features` 表。后续查询直接读缓存。

**理由：** 高德API不提供评论接口（仅 biz_ext 中的 rating/cost），需用LLM从预置评论样本或爬取数据中抽取。缓存避免重复LLM调用。

**替代方案：** 规则关键词匹配 — 准确率不够，中文评论表达多样。

### D3: POI 数据源融合策略

**选择：** 双层检索 + 统一归一

```
Layer 1: place_scenes 表（预置种子，快速，有UGC标签）
Layer 2: 高德实时搜索（AmapClient.search_poi，当候选不足时触发）

→ 合并为 UnifiedPOI 列表
→ 去重（基于 name + lat/lng 相似度）
→ UGC富化（查 ugc_features 表或触发LLM抽取）
```

**理由：** 预置数据保证质量，实时搜索保证覆盖。当 Layer 1 返回 < 10 个候选时自动触发 Layer 2。

### D4: Constraint Solver vs 当前简单过滤

**选择：** 独立求解器模块，替代 `candidate_retriever.py` 中的软过滤逻辑

**理由：** 当前约束检查分散在 candidate_retriever（天气/价格软过滤）和 route_builder（时间/距离硬编码）中。独立求解器统一处理所有约束，输出每条候选路线的可行性评分（而非二元通过/拒绝），让 Route Optimizer 能在约束边界上做权衡。

### D5: Route Optimizer 求解策略

**选择：** 启发式生成 + 全局评分排序

```
1. 从 CandidatePool 中按 stop_type 分组
2. 组合生成：从每组选1-2个，笛卡尔积截断到 ~100 条
3. 约束过滤：ConstraintSolver 评估每条，保留 feasible
4. 评分排序：RouteScorer（新权重体系）打分，取 Top 10
5. LLM 叙事：对 Top 10 生成恢复叙事，取 Top 3 返回
```

**理由：** 穷举所有POI组合是NP-hard，但路线规模小（3-5个stop，每组5-10个候选），启发式足够。比当前贪心方案能探索更多组合。

**替代方案：** 遗传算法/模拟退火 — 复杂度不匹配问题规模，3-5个stop的组合空间有限。

### D6: Feedback 事件模型

**选择：** Event Sourcing 轻量版 — append-only `route_events` 表

| 字段 | 类型 | 说明 |
|------|------|------|
| id | UUID | 主键 |
| user_id | UUID | 用户 |
| route_id | TEXT | 路线标识 |
| event_type | ENUM | view/select/start/poi_arrive/complete/abort |
| poi_id | TEXT | 关联POI（可选） |
| metadata | JSONB | 扩展数据（停留时长、退出原因等） |
| created_at | TIMESTAMP | 事件时间 |

**理由：** Event Sourcing 保留完整行为序列，支持后续分析。不引入消息队列，同步写入 PostgreSQL。

### D7: Preference Learning 算法

**选择：** 指数移动平均（EMA）更新偏好向量

```python
# 每次 poi_arrive 事件触发
preference[scene_type] = α * current_value + (1-α) * reward
# α = 0.85（历史权重），reward 基于事件类型：
#   poi_arrive → 1.0, complete → 1.2, abort → -0.3
```

**理由：** EMA 是最简单的在线学习方案，无需批量训练。冷启动时使用用户声明偏好（从 intent_parser 提取）初始化。5次使用后偏好向量显著变化，满足验收标准A5。

**替代方案：** 协同过滤 — 需要大量用户数据，MVP阶段不可行。

## Risks / Trade-offs

| 风险 | 影响 | 缓解 |
|------|------|------|
| 高德API不提供评论接口 | UGC数据来源受限 | 第一阶段用预置评论样本+LLM抽取；预留大众点评爬虫接口 |
| 启发式生成100条路线可能漏掉最优解 | 路线质量次优 | 评分排序确保 Top 3 是100条中的最优；用户只看3条，感知差异小 |
| Preference Learning 冷启动 | 新用户无个性化 | 用 intent_parser 的声明偏好初始化 profile |
| LLM UGC抽取成本 | 每个新POI需1次LLM调用 | 缓存到 ugc_features 表，同一POI只抽一次 |
| 7个新模块同时开发 | 集成风险高 | 依赖图明确，可分阶段集成（Graph→POI→Solver→Optimizer→Feedback→Preference） |
