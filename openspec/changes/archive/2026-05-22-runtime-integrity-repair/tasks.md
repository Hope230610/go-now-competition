# Tasks: Runtime Integrity Repair

## Phase 0: Data Contract Fixes (P0 — prerequisite for everything)

### Task 0.1: FeedbackService — 完整 event_data
- [x] 修改 `app/services/feedback_service.py` 的 `submit_feedback()`:
  - 从 `RecommendationItem.metadata_` 提取 `space_archetype`、`activity_type`
  - 从关联的 `EmotionAnalysis` 提取 `primary_emotion`
  - 从 `session.experiment_context` 提取 `intervention_type`
  - 写入 InteractionLog 的 `event_data` 包含: `archetype`, `emotion`, `intervention_type`, `place_type`
- **验证**: 写入一个 feedback，查询 InteractionLog 确认 event_data 包含所有字段

### Task 0.2: EventService — 添加 recommendation_saved
- [x] 修改 `app/services/event_service.py`:
  - `ALLOWED_EVENT_TYPES` 添加 `recommendation_saved` 和 `recommendation_unsaved`
  - 添加 handler: 更新 Recommendation 的收藏状态
- **验证**: 发送 `recommendation_saved` 事件，确认不报错，Recommendation 状态更新

### Task 0.3: EventService — 写入 viewed_at
- [x] 修改 `app/services/event_service.py` 的 `recommendation_clicked` handler:
  - 添加 `rec.viewed_at = rec.viewed_at or datetime.now(timezone.utc)`
- **验证**: 发送 `recommendation_clicked` 事件，查询 Recommendation 确认 `viewed_at` 非 NULL

### Task 0.4: BehaviorAggregator — 从 Recommendation 读取 last_emotion/last_archetype
- [x] 修改 `app/services/behavior/behavior_aggregator.py` 的 `compute()`:
  - `_fetch_feedback_records()` 现在从 RecommendationItem.metadata_ 和 EmotionAnalysis 关联读取 archetype/emotion
  - `compute()` 从 enriched feedback records 读取 last_emotion/last_archetype
- **验证**: 写入 feedback 后，查询 UserBehaviorState 确认 `last_emotion` 和 `last_archetype` 非 NULL

### Task 0.5: BehaviorAggregator — extract_patterns 使用完整 event_data
- [x] FeedbackService 现在写入完整的 event_data（archetype, emotion, intervention_type）
- [x] `extract_patterns()` 读取的 key 与 FeedbackService 写入的 key 一致
- **验证**: 写入 3+ 个 feedback（同一 archetype+emotion），查询 patterns 确认包含 `prefers_{archetype}_when_{emotion}`

---

## Phase 1: ScoringService InterventionProfile Integration (P1)

### Task 1.1: ScoringService 接收 InterventionProfile
- [x] 修改 `app/services/scoring_service.py`:
  - `score_candidates()` 添加 `intervention_profile` 参数
  - `__init__` 添加 `place_type_success` 参数
- **验证**: 单元测试确认新参数不影响旧调用（向后兼容）

### Task 1.2: ScoringService 权重动态调整
- [x] 在 `score_candidates()` 中，根据 intervention_profile 调整权重:
  - `novelty_boost > 0` → `weights["novelty"] += novelty_boost`
  - `memory_weight > 0.5` → `history_boost` 上限提升到 0.15
  - `info_density <= 1` → `diversity` 权重降低到 0.05
  - `action_weight > 0.6` → `emotion_match` 权重 += 0.05
- **验证**: 单元测试确认各 intervention_profile 下权重变化正确

### Task 1.3: ScoringService 使用 place_type_success
- [x] 在 `_compute_history_boost()` 中，读取 `place_type_success` dict
- [x] 对当前候选 archetype 的 activity_type，使用对应的成功率替代全局 success_rate
- **验证**: place_type_success={"cafe": 0.8} 时，cafe archetype 的 history_boost 高于 park

### Task 1.4: PipelineAdapter 传递 InterventionProfile 到 ScoringService
- [x] 修改 `app/services/pipeline_adapter.py` 的 `_create_scoring_service()`:
  - 传递 `place_type_success` 从 behavioral_context
- [x] Pipeline Step 2.9 传递 `intervention_profile` 到 `score_candidates()`
- **验证**: 端到端测试确认 InterventionProfile 影响最终推荐排序

---

## Phase 2: Minimal Learning Loop (P1)

### Task 2.1: BehaviorAggregator — 计算 per_place_type 成功率
- [x] 添加 `compute_place_type_success(feedbacks) -> dict[str, float]`
- [x] 写入 trajectory entry 的 `place_type_success` 字段
- **验证**: 写入不同 place_type 的 feedback，查询 trajectory 确认 place_type_success 正确

### Task 2.2: BehaviorAggregator — 计算 per_intervention_type 成功率
- [x] 添加 `compute_intervention_type_success(feedbacks) -> dict[str, float]`
- [x] 写入 trajectory entry 的 `intervention_type_success` 字段
- **验证**: 不同干预策略的 feedback，查询确认 intervention_type_success 正确

### Task 2.3: ProbabilityEstimator 使用 patterns
- [x] `estimate_probability()` 接收 `place_type_success` 参数
- [x] 当 place_type_success 平均值 > 0.5 时，提升 P(go_out)
- **验证**: 有成功 pattern 时 P(go_out) 高于无 pattern 时 (0.426 > 0.390)

### Task 2.4: PolicyEngine 使用 intervention_type_success
- [x] `select_policy()` 接收 `intervention_type_success` 参数
- [x] 如果某策略历史成功率 < 15%，降级为 neutral_suggestion
- [x] empathy_only 对 frozen 用户不降级（唯一安全选项）
- **验证**: 某策略成功率=0.1 时降级；frozen 用户始终获得 empathy_only

---

## Phase 3: Audit & Observability (P2)

### Task 3.1: BehaviorPolicyLog — 回填 outcome
- [x] 创建 `app/repositories/behavior_policy_log.py`
- [x] 修改 `app/services/feedback_service.py`:
  - feedback 提交时，UPDATE behavior_policy_logs SET went_outcome=..., satisfaction=..., mood_after=...
- **验证**: feedback 提交后，查询 behavior_policy_logs 确认 outcome 字段非 NULL

### Task 3.2: 决策审计增强
- [ ] 在 `BehaviorPolicyLog` 写入时，额外记录:
  - `place_type_success` 快照
  - `intervention_type_success` 快照
  - `patterns` 快照
- **验证**: 查询 behavior_policy_logs 确认快照字段有值
- **备注**: 延后 — 当前审计字段已足够调试，快照字段需要新 DB 列

---

## 依赖图

```
Task 0.1 (FeedbackService event_data)
    │
    ├──▶ Task 0.4 (BehaviorAggregator last_emotion)
    │        │
    │        └──▶ Task 0.5 (extract_patterns)
    │
    ├──▶ Task 0.2 (EventService recommendation_saved)
    │
    └──▶ Task 0.3 (EventService viewed_at)

Task 0.4 ──▶ Task 2.1 (place_type_success)
              │
              ├──▶ Task 1.3 (ScoringService place_type_success)
              │        │
              │        └──▶ Task 1.4 (PipelineAdapter wiring)
              │
              └──▶ Task 2.2 (intervention_type_success)
                       │
                       ├──▶ Task 2.3 (ProbabilityEstimator patterns)
                       └──▶ Task 2.4 (PolicyEngine intervention success)

Task 0.1 ──▶ Task 3.1 (BehaviorPolicyLog backfill)
              └──▶ Task 3.2 (审计增强)
```

**预估工期**: 3-4 人天
- Phase 0 (数据契约修复): 1 天 ✓
- Phase 1 (ScoringService 适配): 1 天 ✓
- Phase 2 (学习闭环): 1 天 ✓
- Phase 3 (审计): 0.5 天 (3.1 done, 3.2 deferred)
