# Proposal: Runtime Integrity Repair

> 修复 Go Now 行为数据管道的断裂点，建立最小学习闭环

---

## 问题陈述

Go Now 的行为控制系统（Behavior Control Layer v1）已实现，但数据管道存在 **8 个断裂点**，导致：

1. **行为模式提取是死代码** — `BehaviorAggregator.extract_patterns()` 读取的 `archetype`/`emotion`/`intervention_type` 字段从未被写入
2. **丰富的行为事件被丢弃** — 前端发送 `result_page_viewed`、`scroll_back_detected` 等事件，后端记录但从未消费
3. **评分系统与行为脱节** — `InterventionProfile` 的维度（密度、距离、刺激强度）未接入 `ScoringService`
4. **地点推荐完全静态** — 同一原型→同一情绪映射→同一类型地点，无论历史成功/失败
5. **学习闭环断裂** — 干预成功/失败不反馈到未来推荐

```
当前数据流（断裂）:

  用户反馈 ──▶ FeedbackService ──▶ DB (Recommendation)
                    │                    │
                    ▼                    ▼
              InteractionLog      BehaviorAggregator
              (event_data)        ├─ state ✓
                                  ├─ momentum ✓
                                  ├─ patterns ✗ (读取的 key 不存在)
                                  ├─ last_emotion ✗ (永远 None)
                                  └─ last_archetype ✗ (永远 None)
```

---

## 目标

修复数据管道断裂，建立最小可验证的学习闭环：

```
修复后数据流:

  用户反馈 ──▶ FeedbackService ──▶ DB (Recommendation)
                    │                    │
                    ▼                    ▼
              InteractionLog      BehaviorAggregator
              (完整 event_data)   ├─ state ✓
                                  ├─ momentum ✓
                                  ├─ patterns ✓ (archetype+emotion 成功组合)
                                  ├─ last_emotion ✓
                                  └─ last_archetype ✓
                                       │
                                       ▼
                                  ScoringService
                                  (intervention-aware weights)
                                       │
                                       ▼
                                  下次推荐 = 受历史影响
```

---

## 断裂点 → 修复映射

| # | 断裂点 | 位置 | 修复 | 优先级 |
|---|--------|------|------|--------|
| 1 | `recommendation_saved` 被拒绝 | `EventService.ALLOWED_EVENT_TYPES` | 添加到白名单 | P0 |
| 2 | `result_page_viewed` 等事件未消费 | `BehaviorAggregator` | 无（仅记录，不需修复） | P3 |
| 3 | `Recommendation.viewed_at` 从未写入 | `EventService` | 在 `recommendation_clicked` 时写入 | P1 |
| 4 | `extract_patterns()` 读取不存在的 key | `BehaviorAggregator` + `FeedbackService` | FeedbackService 写入完整 event_data | P0 |
| 5 | `intervention_type` 从未写入 | `FeedbackService` | 在 event_data 中添加 | P0 |
| 6 | `last_emotion`/`last_archetype` 永远 None | `BehaviorAggregator.compute()` | 从 Recommendation 关联数据读取 | P0 |
| 7 | 地点推荐忽略用户历史 | `NearbySearchService` | 基础历史加权（非本阶段重点） | P2 |
| 8 | ScoringService 10% 上限 + 10 次阈值 | `ScoringService` | 降低阈值，提高上限 | P1 |

---

## 实施范围

### 在范围内

- 修复断裂点 #1, #3, #4, #5, #6（数据契约修复）
- ScoringService 接入 InterventionProfile 维度（基础版）
- BehaviorAggregator 激活死代码
- 最小学习闭环：per-place_type + per-intervention_type 成功/失败追踪
- 决策审计日志完善

### 不在范围内

- 地点推荐系统重构（#7 延后）
- ML 模型训练
- 前端事件埋点新增（前端已有事件，修复后端消费即可）
- ScoringService 权重模型重新设计

---

## 预期成果

修复后，系统能够：

1. **正确记录**：每次反馈包含 archetype、emotion、intervention_type
2. **正确聚合**：BehaviorAggregator 输出 patterns、last_emotion、last_archetype
3. **正确评分**：ScoringService 根据 InterventionProfile 调整权重
4. **正确学习**：per-place_type 和 per-intervention_type 的成功/失败率影响下次推荐
5. **可调试**：每次策略决策有完整审计日志
