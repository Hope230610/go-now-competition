## Context

Go Now 当前的路线规划系统是纯规则驱动的：

```
User text → ConstraintExtractor (正则关键词) → ConstraintSet
Emotion → RecoveryProfile → RecoverySequence (stop types)
Candidates → RouteBuilder (贪心 3 策略) → RoutePlans
Routes → RouteScorer (7 维加权) → Scored Routes
```

这条 pipeline 有两个核心问题：

1. **ConstraintExtractor 是关键词匹配**：只能提取显式约束（"3小时"→180min），无法理解隐式意图（"今天很烦"→需要安静环境、低社交压力）
2. **RouteBuilder 是贪心组合**：按 match_score 排序选 POI，无法解释"为什么"，路线缺乏推理感

同时，系统已有完整的基础设施：
- `GeminiClient` 支持 OpenAI 兼容和 Gemini 双 provider，有重试和超时
- `PreferenceExtractionService` 有完整的偏好信号提取和聚合
- `SceneProfile` 有 12 个场景类型的 5 维评分
- `RecoveryGoal` 有目标→场景亲和矩阵
- 前端有完整的路线 UI（RouteCard、RouteTimeline）

本次变更在不改变 API 接口和前端的前提下，用 LLM 增强路线规划的决策能力。

## Goals / Non-Goals

**Goals:**

- 用 LLM 替代 ConstraintExtractor，理解隐式意图（情绪状态、社交需求、回避偏好）
- 用 LLM 替代 RouteBuilder 的组合逻辑，生成有推理的候选路线
- 定义情绪恢复曲线域模型（STRESS→RELEASE→CALM→RETURN），作为路线规划的硬约束
- 定义 8 维地点情绪标签体系，为 POI 提供更精细的情感语义
- 将 PreferenceProfile 注入路线评分（history_affinity 第 8 维）
- LLM 失败时自动降级到现有规则引擎

**Non-Goals:**

- 新增 API 端点或修改现有请求/响应结构
- 前端改动
- 新增数据库表
- Agent Framework（LangGraph、CrewAI）
- 向量数据库、RAG
- TSP 优化器
- UGC 采集

## Decisions

### Decision 1: 新建 `route_agent/` 包，保留 `route_planner/` 作为降级 fallback

**选择**：在 `backend/app/services/route_agent/` 新建 intent_parser.py 和 route_planner.py，不修改原有 `route_planner/` 的核心逻辑。

**理由**：
- 现有规则引擎作为 LLM 降级 fallback，必须保留
- 新包职责清晰：LLM 驱动的决策 vs 规则驱动的组合
- RecoveryRouteGenerator 编排两个引擎，根据 LLM 可用性切换

**替代方案**：
- 直接修改 constraint_extractor.py → 破坏降级路径
- 将 LLM 逻辑注入 RouteBuilder → 职责混乱

### Decision 2: Intent Parser 输出 ParsedIntent，映射回 ConstraintSet

**选择**：LLM 输出更丰富的 `ParsedIntent`（11 个字段），内部提供 `to_constraint_set()` 方法映射回 `ConstraintSet`，保持下游 pipeline 兼容。

**理由**：
- ParsedIntent 承载 AI 理解的深层意图（mood、companions、must_have、avoid）
- ConstraintSet 是下游所有服务的接口契约，不应修改
- 映射逻辑在 ParsedIntent 内部，解耦清晰

### Decision 3: Route Planner Agent 生成候选路线，Route Scorer 做最终排序

**选择**：LLM 生成 3 条候选路线（每条 2-4 个 POI + 推理理由），然后 Route Scorer 做 8 维评分排序。

**理由**：
- LLM 负责"为什么选这些 POI、为什么这个顺序"——这是 AI 推理的核心价值
- Scorer 负责"哪条路线最好"——确定性评分，可测试可验证
- 分离推理（LLM）和评估（规则），保持可控性

### Decision 4: Emotion Recovery Sequence 作为 LLM 的硬约束

**选择**：在 route_planning prompt 中，将恢复曲线作为必须遵守的约束注入，而非仅作为建议。

**理由**：
- STRESS→RELEASE→CALM→RETURN 有心理学依据
- LLM 可能在压力状态下推荐酒吧（"high energy release"），但恢复曲线要求先安静再释放
- 硬约束 = prompt 中用 "必须遵守" 语言，且在输出验证时检查

### Decision 5: Place Emotion Tags 扩展 SceneProfile，不新建独立系统

**选择**：在 `backend/app/domain/place/emotion_tags.py` 定义 8 维标签，同时扩展 `SceneProfile` 增加 nature_score、foodie_score、romantic_score、creative_score 维度。

**理由**：
- SceneProfile 已有 5 维（quiet、recovery、social、novelty、energy）
- 新增 3 维（nature、foodie、creative）扩展到 8 维，与 emotion_tags 对齐
- 不重建数据库，SceneProfile 注册表已有 12 个场景类型
- 情绪标签权重可从 SceneProfile 数值自动推导

### Decision 6: Preference Injection 通过 ScoringWeights 扩展

**选择**：在 `ScoringWeights` 新增 `history_affinity` 字段（默认 0.15），在 `RouteScoreBreakdown` 新增对应字段，scorer 从 PreferenceProfile 计算。

**理由**：
- 最小侵入性修改：只新增 1 个维度，不改现有 7 维的权重逻辑
- RECOVERY_FIRST_WEIGHTS 需要重新平衡（8 维总和 = 1.0）
- 偏好数据来自 `PreferenceExtractionService.get_profile()`，通过 `signal_key` 的 place_type 前缀聚合

## Architecture

```
User text + emotion + location
        │
        ▼
┌─────────────────────────┐
│  Intent Parser (LLM)    │ ← 新增
│  user_text → ParsedIntent│
└────────────┬────────────┘
             │ fallback ↓
    ConstraintExtractor (规则)
             │
             ▼
┌─────────────────────────┐
│  Recovery Sequence      │ ← 增强为域模型
│  emotion → STRESS/      │
│  RELEASE/CALM/RETURN    │
└────────────┬────────────┘
             │
             ▼
┌─────────────────────────┐
│  Candidate Retriever    │ (不变)
│  stop_types → POIs      │
└────────────┬────────────┘
             │
             ▼
┌─────────────────────────────────┐
│  Route Planner Agent (LLM)  ← 新增
│  ParsedIntent + POIs + Profile  │
│  → 3 RouteCandidates + reasons  │
└────────────┬────────────────────┘
             │ fallback ↓
    RouteBuilder (贪心规则)
             │
             ▼
┌─────────────────────────────┐
│  Route Scorer (8 维)    ← 增强
│  + history_affinity         │
│  (PreferenceProfile 注入)   │
└────────────┬────────────────┘
             │
             ▼
      RoutePlanResponse (不变)
```

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| LLM 输出不可控（非 JSON、字段缺失） | `_extract_json` + Pydantic 校验 + 降级到规则引擎 |
| LLM 延迟增加（2 次 LLM 调用 vs 0 次） | intent_parsing 用低 temperature + 短 prompt；route_planning 限制候选 POI 数量 |
| LLM 不遵守恢复曲线约束 | prompt 中硬约束 + 输出验证检查 sequence alignment |
| history_affinity 权重破坏现有评分平衡 | 默认权重 0.15，冷启动时返回 0.5（中性），不影响排序 |
| 前端不兼容新增字段 | history_affinity 是 RouteScoreBreakdown 的可选新增字段，前端用 `?.` 访问 |
