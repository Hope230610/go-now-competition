## Why

用户表达"想出去透透气"时，系统识别为 restless，Behavior Probability 计算 p_go_out=0.13（基于历史行为状态），Policy Engine 输出 empathy_only，最终无推荐。

根本原因：Runtime Core 缺少 Action Intent Layer。系统只能识别情绪状态，无法识别行动意图。历史推断信号（p_go_out）压制了用户当下的声明信号（"想出去"）。

Go Now 是出行决策产品，不是陪聊产品。用户已经伸出手指说"想出去"，系统必须接住，而不是继续分析他为什么伸手。

## What Changes

- **新增 Action Intent Layer**：在 Emotion Analysis 和 Behavior Probability 之间插入意图检测步骤（Step 1.2），纯规则实现，零 LLM 调用
- **新增 Intent Taxonomy V1**：三个意图类型 — GO_OUT（想出去）、STAY（不想出去）、UNKNOWN（未表达）
- **新增 Recommendation Floor Constraint**：当 intent=GO_OUT 时，Intervention Dial 强制保证 info_density >= 1，不跳过推荐相关 pipeline 步骤
- **Policy Engine 不变**：推荐约束在 Dial 层实现，Policy 选择逻辑不改动

## Capabilities

### New Capabilities
- `action-intent-detection`: 从用户输入中检测行动意图（GO_OUT / STAY / UNKNOWN），规则优先，零 LLM 成本

### Modified Capabilities
- `intervention-dial`: 新增 recommendation_required floor constraint
- `pipeline-runtime`: 新增 Step 1.2 Action Intent Detection，PipelineContext 透传 ActionIntent

## Impact

- **新增文件**：`app/services/behavior/intent_detector.py`、`app/schemas/action_intent.py`
- **修改文件**：`app/spec/runtime/ai_pipeline.py`（新增 Step 1.2）、`app/services/behavior/intervention_dial.py`（floor constraint）、`app/spec/runtime/context.py`（透传字段）、`app/models/behavior/behavior_policy_log.py`（审计字段）、`app/services/pipeline_adapter.py`（日志持久化）
- **数据库**：BehaviorPolicyLog 新增 `action_intent_type`、`action_intent_matched_pattern`、`recommendation_required` 字段（Alembic migration）
- **前端**：无变更
- **Governance**：Intent 检测为确定性规则，不引入新的 AI 不可控风险。recommendation_required 是 floor constraint 而非 policy override，不改变治理边界

## Non Goals

本次不做：Intent Strength Scoring、Intent Learning、Intent Memory、Intent Personalization、Social Intent、Indoor Recommendation、Behavior Probability 重构、Policy Engine 重构
