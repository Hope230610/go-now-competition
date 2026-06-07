## Context

当前 Go Now 的 AI Pipeline 是单 LLM 架构：`PipelineAdapter` 创建三个 LLM callable（emotion / recommendation / motivation），全部路由到同一个 `GeminiClient.generate_raw()`。情绪分析是 Pipeline 中最关键的步骤（Step 1），直接影响后续所有环节（场景匹配、推荐排序、行为推动），但目前没有多视角交叉验证机制。

POI 推荐方面，`SpecBoundAIPipeline` 在 Step 2.95 进行 POI 检索，使用 `EmotionSpaceScorer` 进行评分排序，但评分公式中没有融入地点情绪标签（`place_emotion_tags` 的 `contextual_attrs`），这些标签存储了氛围、人群密度、环境等信息，是提升推荐精准度的关键信号。

前端 `Result.tsx` 已支持多推荐卡片的横向滚动展示（`recommendations` 已是数组），但后端实际只输出 Top-1，用户没有选择权。

**约束**：架构 FROZEN 直到 Ignition (L4) 达成。本次变更不改变 Pipeline 步骤顺序或 API 路由结构，只在现有步骤内扩展能力。

## Goals / Non-Goals

**Goals:**
- 情绪分析阶段引入多模型并行评估，通过共识机制提升准确率，单模型故障时自动降级
- POI 检索评分融入地点情绪标签和用户偏好，生成更精准的动态推荐分数
- Pipeline 输出 Top-3 推荐列表，前端展示多方案并支持用户选择
- 用户选择信号回流反馈系统，丰富后续个性化学习的数据源

**Non-Goals:**
- 不引入新的 Pipeline 步骤或改变现有步骤顺序
- 不实现完整的 A/B 测试框架（只做多模型共识）
- 不实现实时模型路由或动态 provider 切换（只做并行 + 共识）
- 不改变现有的 governance 或 orchestrator 架构
- 不添加新的数据库迁移（共识结果存在现有的 `raw_analysis` JSON 字段中）

## Decisions

### Decision 1: 多模型共识放在 PipelineAdapter 层，不侵入 SpecBoundAIPipeline

**选择**：在 `PipelineAdapter` 的 `_make_emotion_llm_callable()` 中实现多模型并行调用，返回共识结果。`SpecBoundAIPipeline` 的 `_wrap_emotion_llm` 不感知多模型，只接收一个 callable。

**理由**：Pipeline 是 spec-driven 的 runtime，步骤定义来自 OpenSpec，不应因实现细节（多 provider）而修改步骤逻辑。Adapter 层是适配器，天然适合承担多 provider 编排。

**替代方案**：在 `GeminiClient` 内部做多 provider —— 但 Client 是单 provider 的 SDK 封装，增加编排职责会违反单一职责。

### Decision 2: 共识算法采用多数投票 + 置信度加权

**选择**：多个模型各自输出情绪标签 + 置信度，采用以下策略聚合：
1. 若 2/3+ 模型一致 → 直接采纳
2. 若三方分歧 → 取置信度最高的结果
3. 若任一模型超时/失败 → 降级到原单 LLM

**理由**：情绪分类是有限标签空间（~15 个一级标签），多数投票在标签空间有限时效果好且可解释。置信度加权处理三方分歧的兜底。

**替代方案**：LLM-as-judge 让一个模型做裁判 —— 增加一次 LLM 调用延迟，且裁判模型本身也可能误判。

### Decision 3: 地点情绪标签通过 score component 注入，不修改评分公式结构

**选择**：在 `unified-place-scoring` 的 `RecommendationScore` 中新增 `emotion_tag_fit` component，与现有 affinity/need/atmosphere 并列。权重通过 weight governance 管理。

**理由**：`place_emotion_tags` 的 `contextual_attrs`（atmosphere, crowd_level, setting, noise_level）与现有 `atmosphere_fit` 维度有重叠但不完全相同。新增独立 component 保持向后兼容，通过 weight governance 控制影响力。

**替代方案**：合并到 `atmosphere_fit` —— 但语义不同（atmosphere_fit 是场景匹配，emotion_tag_fit 是用户偏好 × 地点属性），合并会导致权重不可解释。

### Decision 4: Top-3 推荐在 Step 2.95 后分叉，不改变 Step 2.7 的 Top-1 Archetype 选择

**选择**：Step 2.7 仍选 Top-1 Archetype（保持现有逻辑），Step 2.95 POI 检索时基于评分取 Top-3 POI，每个 POI 独立生成推荐理由（Step 3 Expression）。

**理由**：Archetype 是场景原型（如"安静独处空间"），一个 archetype 下可以有多个 POI 候选。保持 archetype 选择不变，只在 POI 层面做 Top-K，变更最小且语义清晰。

**替代方案**：在 archetype 层面做 Top-3 —— 但 archetype 是规则引擎输出，不涉及 LLM，扩展为 Top-3 意味着后续 3×3=9 次 LLM 调用，成本和延迟不可接受。

### Decision 5: 前端选择反馈复用现有 submitFeedback 接口

**选择**：用户在 Result 页面选择某个推荐时，调用现有 `submitFeedback` 接口，新增 `selection_type: "chosen"` / `"not_chosen"` 字段。

**理由**：现有反馈接口已支持 per-item explicit feedback，扩展字段比新增端点成本低，且复用已有的去重、聚合、归一化逻辑。

**替代方案**：新增 `/selection` 端点 —— 增加后端开发和维护成本，且选择本质上是一种显式反馈。

## Risks / Trade-offs

- **[多模型延迟]** 并行调用 3 个模型，总延迟 = max(各模型延迟)，而非 sum。但任一模型慢会拖慢整体。→ Mitigation：每个模型调用设独立超时（5s），超时即降级，不影响主链路。
- **[成本增加]** 从 1 次 LLM 调用变为 3 次（情绪分析阶段）。→ Mitigation：多模型共审仅用于情绪分析（最关键步骤），推荐和动机仍用单 LLM。共识结果可缓存相似输入。
- **[共识正确性]** 多数投票假设多数模型正确，但在边缘情绪（如"疲惫但兴奋"的混合态）可能三个模型都误判。→ Mitigation：保留原 LLM 的置信度分数，低置信度时 fallback 到规则引擎的 emotion taxonomy。
- **[API 兼容性]** `AnalyzeResponse.recommendations` 已是数组，扩展到 Top-3 理论上不破坏 schema。→ Mitigation：前端需处理 1-3 条推荐的边界情况（现有 Result.tsx 已支持多卡片）。
- **[Governance 预算]** 多模型调用增加 token 消耗，可能触发 budget policy 拦截。→ Mitigation：在 `context_budget_policy` 中为共识调用单独设置预算池，不占用主 pipeline 预算。
