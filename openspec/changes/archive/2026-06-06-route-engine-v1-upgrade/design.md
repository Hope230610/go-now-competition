## Context

Go Now 路线规划引擎代码架构已完整（V1 rule-based + V2 graph-based 双 pipeline），但存在三个"数据空转"问题：

1. **Emotion Space Map 未填数据** — `place_emotion_profiles` 表为空，graph 查询结果退化为 category fallback
2. **UGC 特征冷启动** — 逐条 LLM 提取无批量管道，`ugc_features` 表覆盖不足
3. **无 Route Replanning** — 调整只是重新排序，不支持替换站点/时间线重算

技术栈：FastAPI · Python 3.12 · SQLAlchemy 2.0 (async) · PostgreSQL · Alembic · Pydantic · Gemini API

关键约束：Beta Freeze 阶段，本次属于 Data + Performance 范畴，不新增页面或新 AI pipeline 步骤。

## Goals / Non-Goals

**Goals:**

- G1: 从种子 POI 数据自动批量生成 Emotion Space Map（place_emotion_profiles），使 graph 查询返回真实情绪评分而非 category default
- G2: 实现 UGC 批量处理管道（JSON/CSV → Gemini batch → ugc_features 表），将覆盖率从 ~0% 推到种子 POI 的 80%+
- G3: 实现 Route Replanning API，支持保留已完成站点 + 约束更新 + 后续站点替换 + 时间线重算
- G4: Route Engine V2 pipeline 强制集成 Emotion Space Map，optimizer 的 emotion_fit 评分使用真实 place_emotion_profiles 数据
- G5: 行为闭环增加 dwell-time 加权信号

**Non-Goals:**

- 不做前端 UI 修改（RouteResult.tsx 不改）
- 不做长期记忆 / 个性化深度优化（仅增强 dwell-time 信号）
- 不做全量城市 POI 覆盖（仅处理 seed 数据范围内的城市）
- 不做实时天气 API 集成（Replanning 的天气参数由调用方传入）
- 不做大众点评/小红书的自动爬虫（UGC 语料以本地 JSON/CSV 形式提供）

## Decisions

### D1: Emotion Space Map 生成策略 — 脚本化 seed 填充，非实时计算

**选择**：编写 `scripts/seed_emotion_profiles.py`，遍历 seed POI → 查 UGC features → 结合 category + UGC → 调用 LLM 生成 emotion_scores → 写入 `place_emotion_profiles` 表。

**替代方案**：
- A: 在 route planning 实时计算 → 每次请求都调 LLM，延迟不可接受
- B: 规则映射（category → fixed scores）→ 精度太低，无法区分同类 POI 的氛围差异

**理由**：seed 数据是有限的（通常 200-500 条/城市），一次性脚本填充后所有后续请求都走 cache，成本/延迟最优。

### D2: UGC 批量处理 — 本地脚本 + 进度追踪，非 Celery 异步任务

**选择**：`UGCBatchProcessor` 作为同步 Python 类，接受 JSON/CSV 输入，按批次调用 Gemini API，带进度条（tqdm）和错误重试（3 次 exponential backoff），结果直接写入 DB。

**替代方案**：
- A: Celery + Redis 异步任务队列 → 过度工程化，当前没有 Celery 基础设施
- B: 在 route planning 中 lazy load → 冷启动问题依旧，首批请求体验差

**理由**：Beta 阶段数据量小（几百条 POI），同步脚本 5-10 分钟可跑完，无需引入额外基础设施。

### D3: Route Replanning — 新增独立 service，复用现有 optimizer/solver

**选择**：新建 `RouteReplanner` 类，接口为 `replan(original_route, completed_stops, updated_constraints, context) -> RoutePlan`。内部逻辑：从 completed_stops 之后切分 → 用 updated_constraints 构建新的 ConstraintSet → 调用 RouteOptimizer 生成后续站点候选 → 拼接已完成站点 + 新站点 → 时间线重算。

**替代方案**：
- A: 在现有 RecoveryRouteGenerator 上加 flag → 职责不清，已有 2 个 pipeline 够复杂了
- B: 前端做 replanning → 逻辑泄露到客户端，不可控

**理由**：独立 service 职责清晰，可复用 optimizer/solver 的评分和约束逻辑，API 层只需一个新端点。

### D4: Route Engine 集成 Emotion Space Map — 在 CandidateRetriever 层注入

**选择**：修改 `CandidateRetriever`，在为每个 stop_type 检索候选 POI 时，查询 `place_emotion_profiles` 表获取 emotion_scores，附加到 UnifiedPOI 的 `emotion_features` 字段。RouteOptimizer 的 `emotion_fit` 评分直接使用这个字段。

**替代方案**：
- A: 在 RouteOptimizer 层查 → optimizer 不应该有 DB 访问，职责越界
- B: 在 POIUniverse 层注入 → POIUniverse 已经够复杂，且 emotion_profiles 不是 POI 的固有属性

**理由**：CandidateRetriever 已经负责"为每个 stop_type 获取候选并富化"，emotion_profiles 是自然的富化维度。

### D5: dwell-time 加权偏好 — 修改 EMA reward 计算

**选择**：在 `PreferenceLearningService._compute_reward()` 中，当 event_type 为 `poi_arrive` 时，检查 metadata 中的 `dwell_minutes`。若 dwell_minutes > expected_dwell * 1.5，reward 从 1.0 提升到 1.3；若 dwell_minutes < expected_dwell * 0.5，reward 降到 0.6。

**理由**：实际停留时间是比"是否到达"更强的偏好信号。待了远超预期说明用户喜欢，快速离开说明不喜欢。

### D6: noise_level 维度加入 UGCFeatureVector

**选择**：在 `UGCFeatureVector` 中新增 `noise_level: float = 0.5`（0=安静，1=吵闹）。`ugc_extraction.txt` prompt 更新以支持提取该维度。已有缓存的 POI 在下次过期时自动获得 noise_level。

**理由**：当前 quiet_score 混合了"氛围安静"和"噪音水平"两个语义，拆分后更精确。但不破坏已有数据——旧记录的 noise_level 使用默认值 0.5。

## Risks / Trade-offs

| Risk | Mitigation |
|------|-----------|
| Gemini API quota 被批量 UGC 提取耗尽 | 限制并发 2 QPS，每批 10 条，总批次间隔 5s。提供 `--dry-run` 模式预估 token 消耗 |
| seed_emotion_profiles 脚本产出的情绪评分质量未经人工验证 | V1 阶段接受 LLM 输出质量；脚本记录 confidence 字段，后续可人工标注校准 |
| Replanning 的"已完成站点"依赖前端正确上报 poi_arrive 事件 | 通过 route_events 表的 poi_arrive 记录判断，不依赖前端 state |
| 增加 noise_level 破坏已有 UGC 缓存 | 新字段有默认值 0.5，旧数据无需迁移，过期后自然补充 |
| Replanning 频繁调用导致 optimizer 性能瓶颈 | replan 限制候选 POI 池为"当前位置 3km 内"，组合数远小于全量规划 |

## Migration Plan

1. **Phase 0 — Migration**：新增 Alembic migration，为 `ugc_features` 表增加 `noise_level` 列（默认 0.5）
2. **Phase 1 — Data Fill**：运行 `seed_emotion_profiles.py` 填充 place_emotion_profiles
3. **Phase 2 — UGC Batch**：运行 `ugc_batch_processor.py` 批量处理 UGC 语料
4. **Phase 3 — Code Deploy**：部署 RouteReplanner、CandidateRetriever 升级、dwell-time 加权
5. **Phase 4 — 验证**：端到端测试 `/routes/plan` 和 `/routes/replan`

**回滚策略**：每个 Phase 独立可回滚。Phase 1/2 的数据表变更不影响现有逻辑（新字段有默认值）。Phase 3 的代码变更有 feature flag（`ENABLE_EMOTION_MAP_SCORING`）可关闭。

## Open Questions

- O1: seed POI 数据当前量级是多少？如果 < 100 条/城市，Emotion Space Map 的意义有限，需要先扩充 seed
- O2: UGC 语料以什么格式提供？需要约定 JSON schema（poi_name, poi_type, reviews[]）
- O3: Replanning 的"商户状态"数据来源是什么？高德 API 是否有商户营业状态查询？
- O4: 是否需要支持"多用户并发 replan"的场景？还是单用户本地使用？
