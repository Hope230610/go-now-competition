# Spec: Pipeline Output Completeness

## 背景

V2 pipeline 当前只返回入选的 Top 3 路线，不返回被淘汰的候选 POI 及原因。比赛评审需要看到系统的可解释性——为什么选了 A 而不是 B。

## 需求

### 淘汰 POI 追踪

在 V2 pipeline 的两个阶段收集淘汰信息：

1. **ConstraintSolver 阶段**：硬约束过滤（时间、距离、排队、预算）
2. **RouteOptimizer 阶段**：评分排序后未入选 Top 3 的候选

每个被淘汰的 POI 记录：
- `place_id`: string
- `place_name`: string
- `reason`: 人类可读的中文理由（如 "排队风险较高，当前时间段预计等待超过 30 分钟"）
- `reason_category`: 枚举值（time_exceed / distance_exceed / queue_risk / crowd_risk / budget_exceed / low_emotion_fit / duplicate_scene）

### 输出格式

在 `RoutePlanResponse` 中新增：
```json
{
  "routes": [...],
  "eliminated_pois": [
    {
      "place_id": "abc123",
      "place_name": "热门火锅店",
      "reason": "排队风险较高，周末晚餐时段预计等待超过 40 分钟",
      "reason_category": "queue_risk"
    }
  ]
}
```

### 数量限制

- 最多返回 5 个被淘汰 POI（按 reason 严重度排序）
- 同一 reason_category 最多 2 个

## 验收标准

- [ ] POST /routes/plan 响应包含 `eliminated_pois` 字段
- [ ] 每个 eliminated_poi 有 place_id, place_name, reason, reason_category
- [ ] reason 为中文且可解释
- [ ] 不影响现有路线生成逻辑和性能
