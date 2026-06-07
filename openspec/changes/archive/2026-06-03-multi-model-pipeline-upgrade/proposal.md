## Why

当前 AI Pipeline 的情绪分析完全依赖单一 LLM 调用（Gemini），缺乏多视角交叉验证，容易产生误判。POI 推荐只输出 Top-1 结果，用户缺乏选择权，无法形成有效的反馈闭环。升级为多模型共审 + Top-3 展示，能同时提升情绪分析准确率和用户决策满意度，为后续个性化学习提供更丰富的信号。

## What Changes

- **多模型共审（Multi-Model Consensus）**：在 `PipelineAdapter` 中新增多模型并行调用层，对用户输入进行情绪评估和行为意图分析，汇总后生成共识结果。原 LLM 作为 fallback 保障。
- **动态情绪标签注入（Dynamic Emotion Tag Scoring）**：在 `SpecBoundAIPipeline` Step 2.95 POI 检索时，将 `EmotionSpaceMap`、地点情绪标签（`place_emotion_tags`）、用户偏好信号融合为动态推荐分数，替代纯规则排序。
- **Top-3 推荐与反馈闭环（Top-K Recommendation）**：Pipeline 输出 Top-3 推荐列表（含 POI 信息、评分、推荐理由），前端 Result 页面支持多方案展示和用户选择，选择结果写入反馈系统。

## Capabilities

### New Capabilities
- `multi-model-consensus`: 多模型并行评估与共识机制，包括调用编排、结果聚合、降级策略
- `top-k-recommendation`: Top-K 推荐列表生成、排序、前端展示与用户选择交互

### Modified Capabilities
- `emotion-scene-matching`: 情绪分析阶段引入多模型共识输出，场景匹配输入来源扩展
- `unified-place-scoring`: 评分逻辑增加情绪标签动态权重，与多模型共识结果联动
- `recommendation-feedback`: 反馈接口扩展支持 Top-K 选择信号（用户选了哪个推荐、未选哪些）

## Impact

- **后端代码**：`pipeline_adapter.py`（多模型调用层）、`ai_pipeline.py`（动态评分注入）、`client.py`（新增多 provider 并发）、`sessions.py`（响应结构扩展）、discovery schemas（Top-K 输出）
- **前端代码**：`Result.tsx`（多方案 UI）、`apiService.ts`（接口类型扩展）、`useAppStore.ts`（新增选择状态）
- **API**：`AnalyzeResponse.recommendations` 从单条扩展为数组（已是数组，需确认上限为 3）；新增选择反馈端点或扩展现有 `submitFeedback`
- **依赖**：新增 `minimax` / `mimo` 等 AI provider 配置项，需环境变量支持
- **Governance**：多模型调用增加预算消耗，需更新 `context_budget_policy` 约束；共识结果需纳入审计日志
