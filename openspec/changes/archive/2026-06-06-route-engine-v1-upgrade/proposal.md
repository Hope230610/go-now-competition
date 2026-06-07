## Why

Go Now 的路线规划引擎在代码层面已相当完整（IntentParser → POIUniverse → RouteOptimizer → Feedback 全链路），但三个关键模块缺乏**数据就绪度**和**运行时集成深度**：

1. **Emotion Space Map** 的 domain 模型和 graph 查询已实现，但 `place_emotion_profiles` 表是空的——没有从种子 POI 数据自动填充的脚本，导致场景匹配退化为 category-only 逻辑。
2. **UGC 特征**是逐条 LLM 提取的，没有批量处理管道。`ugc_features` 表冷启动严重，crowd_score/wait_risk/recovery_value 全部依赖 category fallback，个性化无从谈起。
3. **路线调整**只做了重新排序（调整 RouteScorer 权重），缺乏真正的 **Route Replanning**：用户实时反馈（"不想走了"/"时间超了"/商户关门）无法触发后续站点的替换和时间线重算。

本次升级的目标是：**把已实现的代码模块从"架构完整但数据空转"推进到"数据充填、端到端可运行、支持动态重规划"**。

## What Changes

- **Emotion Space Map V1 数据生成**：编写 seed 脚本，从种子 POI 数据批量生成 `place_emotion_profiles` 记录（emotion_scores + recovery_scores + scene_tags），填满 graph 查询所需的基础数据层。
- **UGC 批量处理管道**：新增 `UGCBatchProcessor`，支持从 JSON/CSV 批量导入评论语料 → 调用 Gemini 批量提取 UGCFeatureVector → 写入 `ugc_features` 表，并提供进度追踪和错误重试。
- **Route Replanning Engine**：新增 `POST /routes/replan` 端点和 `RouteReplanner` 服务，支持：保留已完成站点 + 约束更新（时间延迟/天气/商户状态/用户偏好变更）+ 重新生成后续站点 + 时间线重算。
- **Route Engine 集成升级**：在 V2 pipeline 中强制接入 Emotion Space Map 查询（替代 pure category fallback），RouteOptimizer 的 `emotion_fit` 评分直接使用 place_emotion_profiles 数据。
- **行为闭环增强**：feedback 事件增加 `poi_dwell_actual`（实际停留时长）字段，preference learning 增加 dwell-time 加权信号。

## Capabilities

### New Capabilities

- `route-replanning`: 动态路线重规划引擎——根据用户实时输入（情绪变化、时间延迟、商户状态、天气突变）重新生成后续站点，保留已完成站点的上下文。
- `ugc-batch-processing`: UGC 评论批量处理管道——从 JSON/CSV 语料批量提取 UGCFeatureVector，支持进度追踪、错误重试、增量更新。

### Modified Capabilities

- `route-planning`: 路线规划 V2 pipeline 升级——强制集成 Emotion Space Map（place_emotion_profiles 查询），替代纯 category-based 候选评分；新增 replan 入口。
- `emotion-space-graph`: 新增 seed 数据自动生成脚本——从 seed POI 批量构建 place_emotion_profiles 记录，填满 Emotion → Place 的 graph edges。
- `preference-learning`: 增加 dwell-time 加权的偏好更新信号——poi_arrive 事件携带实际停留时长，长停留 → 更强正向信号。
- `ugc-intelligence`: 支持批量提取模式（与 ugc-batch-processing 配合），增加 `noise_level` 维度。

## Impact

- **新增文件**：`backend/scripts/seed_emotion_profiles.py`（seed 脚本）、`backend/app/services/ugc/batch_processor.py`（批量处理器）、`backend/app/services/route_planner/replanner.py`（重规划引擎）、`backend/app/api/v1/routes.py`（新增 replan 端点）
- **修改文件**：`backend/app/services/route_planner/recovery_route_generator.py`（V2 集成 Emotion Map）、`backend/app/services/route_optimizer/optimizer.py`（评分公式使用 emotion_profiles）、`backend/app/services/preference_learning/service.py`（dwell-time 加权）、`backend/app/services/ugc/models.py`（新增 noise_level）、`backend/app/schemas/route.py`（ReplanRequest/Response）
- **数据库**：可能需要新增 migration（replan 上下文缓存、noise_level 字段）
- **AI 依赖**：批量 UGC 提取会消耗 Gemini API quota，需要控制并发和批次大小
- **前端**：本次不动 UI，但 replan API 需要在后续前端迭代中接入
