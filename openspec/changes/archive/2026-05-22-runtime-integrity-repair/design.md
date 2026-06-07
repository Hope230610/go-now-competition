# Design: Runtime Integrity Repair

## 技术决策

### Decision 1: FeedbackService 写入完整 event_data

**断裂点 #4, #5**: `FeedbackService.submit_feedback()` 写入的 `event_data` 缺少 `archetype`、`emotion`、`intervention_type`，导致 `BehaviorAggregator.extract_patterns()` 永远提取不到模式。

**方案**: FeedbackService 在写入 InteractionLog 时，从 Recommendation 关联数据中提取完整上下文。

```python
# 当前 (断裂):
event_data = {
    "recommendation_item_id": item_id,
    "went_out": went_out,
    "satisfaction": satisfaction,
    "mood_after": mood_after,
}

# 修复后:
event_data = {
    "recommendation_item_id": item_id,
    "went_out": went_out,
    "satisfaction": satisfaction,
    "mood_after": mood_after,
    # 从 RecommendationItem.metadata_ 提取:
    "archetype": metadata.get("space_archetype"),
    "emotion": session.emotion_analysis.primary_emotion,
    "intervention_type": session.experiment_context.get("variant"),
    "place_type": metadata.get("activity_type"),
}
```

**依赖**: RecommendationItem 已存储 `metadata_` JSONB，包含 `space_archetype` 和 `activity_type`。

---

### Decision 2: BehaviorAggregator 从 Recommendation 直接读取 last_emotion/last_archetype

**断裂点 #6**: `compute()` 从 InteractionLog 的 `feedback_submitted` 事件中读取 `emotion` 和 `archetype`，但这些 key 不存在。

**方案**: 改为从 `Recommendation` + `RecommendationItem` + `EmotionAnalysis` 关联数据直接读取。

```python
# 当前 (断裂):
for log in logs:
    if log["event_type"] == "feedback_submitted":
        data = log.get("event_data", {})
        last_emotion = data.get("emotion")        # 永远 None
        last_archetype = data.get("archetype")    # 永远 None

# 修复后:
# 直接从最近的 Recommendation 读取
last_rec = feedbacks[-1] if feedbacks else None
if last_rec:
    last_archetype = last_rec.get("archetype")    # 从 RecommendationItem.metadata_
    last_emotion = last_rec.get("emotion")         # 从关联的 EmotionAnalysis
```

---

### Decision 3: ScoringService 接入 InterventionProfile（基础版）

**断裂点 #8**: 当前 ScoringService 使用固定权重，InterventionProfile 的维度（info_density、novelty_boost、memory_weight）未影响评分。

**方案**: `score_candidates()` 接收可选 `intervention_profile` 参数，调整以下权重：

| InterventionProfile 字段 | 影响的 ScoringService 权重 |
|--------------------------|--------------------------|
| `novelty_boost > 0` | `novelty` 权重 += novelty_boost |
| `memory_weight > 0.5` | `history_boost` 上限提升到 0.15 |
| `info_density <= 1` | `diversity` 权重降低到 0.05 |
| `action_weight > 0.6` | `emotion_match` 权重 += 0.05 |

**不改变**: ScoringService 的 6 个基础维度不变，只调整权重系数。

---

### Decision 4: 最小学习闭环 — per_place_type + per_intervention_type 成功率

**当前**: `history_boost` 使用全局 `success_rate`（需要 10 次相同 emotion+scenario 的 feedback）。

**方案**: 新增轻量级统计：

```python
# 新增到 BehaviorAggregator 或独立函数:
def compute_place_type_success(feedbacks: list[dict]) -> dict[str, float]:
    """per-place_type 成功率: {"cafe": 0.7, "park": 0.3}"""
    ...

def compute_intervention_type_success(feedbacks: list[dict]) -> dict[str, float]:
    """per-intervention_type 成功率: {"empathy_only": 0.0, "gentle_push": 0.6}"""
    ...
```

**存储**: 在 `UserBehaviorState.recent_patterns` JSONB 中添加：

```json
{
  "place_type_success": {"cafe": 0.7, "park": 0.3, "gym": 0.8},
  "intervention_type_success": {"empathy_only": 0.0, "gentle_push": 0.6}
}
```

**消费**: ScoringService 读取 `place_type_success`，对历史成功率高的 archetype 提升 `history_boost`。

---

### Decision 5: EventService 白名单扩展

**断裂点 #1**: `recommendation_saved` 被 `ALLOWED_EVENT_TYPES` 拒绝。

**方案**: 添加到白名单，并在 handler 中更新 Recommendation 状态。

```python
ALLOWED_EVENT_TYPES = {
    ...,
    "recommendation_saved",       # 新增
    "recommendation_unsaved",     # 新增
}
```

---

### Decision 6: Recommendation.viewed_at 写入

**断裂点 #3**: `viewed_at` 字段从未被写入。

**方案**: 在 EventService 的 `recommendation_clicked` handler 中，同时写入 `viewed_at` 和 `acted_at`。

```python
# recommendation_clicked handler:
rec.viewed_at = rec.viewed_at or now  # 首次查看
rec.acted_at = now                     # 点击行动
```

---

## 数据流修复后

```
用户操作 ──▶ EventService ──▶ InteractionLog (完整 event_data)
                │
                ├─ recommendation_clicked → 写入 viewed_at, acted_at
                ├─ recommendation_saved → 记录收藏行为
                └─ feedback_submitted → 包含 archetype, emotion, intervention_type

FeedbackService ──▶ Recommendation (went_outcome, satisfaction, mood_after)
                    │
                    └──▶ BehaviorAggregator
                          ├─ state ✓
                          ├─ momentum ✓
                          ├─ patterns ✓ (archetype+emotion 成功组合)
                          ├─ last_emotion ✓
                          ├─ last_archetype ✓
                          ├─ place_type_success ✓ (新增)
                          └─ intervention_type_success ✓ (新增)
                               │
                               ▼
                          UserBehaviorState (更新)
                               │
                               ▼
                          下次 Pipeline
                          ├─ ProbabilityEstimator (使用 patterns)
                          ├─ PolicyEngine (使用 intervention_type_success)
                          └─ ScoringService (使用 place_type_success + InterventionProfile)
```
