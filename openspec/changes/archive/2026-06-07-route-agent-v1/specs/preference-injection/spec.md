## Capability: preference-injection

将用户历史偏好注入路线评分，新增 history_affinity 第 8 维。

### Behavior

**新增评分维度**：`history_affinity` — 衡量路线中的 POI 类型与用户历史访问偏好的匹配度。

**计算方式**：

```
history_affinity = Σ(stop_place_type_preference_weight) / len(stops)
```

其中 `stop_place_type_preference_weight` 来自 PreferenceProfile：
1. 从 `PreferenceExtractionService.get_profile(user_id)` 获取所有 `PreferenceSignal`
2. 筛选 `signal_key` 以 `place_type:` 前缀开头的信号（如 `place_type:cafe`, `place_type:park`）
3. 每个信号的 `value`（衰减后的偏好值 [0, 1]）× `confidence`（信号置信度）= 该 place_type 的权重
4. 路线中每个 stop 的 place_type 查找对应权重，求平均

**冷启动处理**：
- 无偏好信号（信号数 < 3）→ history_affinity = 0.5（中性，不影响排序）
- 部分 place_type 无信号 → 该 stop 的权重 = 0.5

**ScoringWeights 变更**：

```python
# 原 7 维 → 新 8 维
@dataclass
class ScoringWeights:
    emotion_fit: float = 0.20       # 0.25 → 0.20
    distance_cost: float = 0.10     # 0.15 → 0.10
    time_cost: float = 0.10         # 0.15 → 0.10
    crowd_risk: float = 0.10        # 不变
    preference_match: float = 0.10  # 0.15 → 0.10
    novelty: float = 0.10           # 不变
    recovery_value: float = 0.15    # 0.10 → 0.15
    history_affinity: float = 0.15  # 新增
```

总和 = 0.20 + 0.10 + 0.10 + 0.10 + 0.10 + 0.10 + 0.15 + 0.15 = 1.0

**RECOVERY_FIRST_WEIGHTS 变更**：

```python
RECOVERY_FIRST_WEIGHTS = ScoringWeights(
    emotion_fit=0.15,
    distance_cost=0.08,
    time_cost=0.08,
    crowd_risk=0.08,
    preference_match=0.08,
    novelty=0.08,
    recovery_value=0.30,
    history_affinity=0.15,
)
```

**RouteScoreBreakdown 变更**：

```python
class RouteScoreBreakdown(BaseModel):
    # 现有 7 维（不变）
    emotion_fit: float
    distance_cost: float
    time_cost: float
    crowd_risk: float
    preference_match: float
    novelty: float
    recovery_value: float
    # 新增
    history_affinity: float = Field(default=0.5, ge=0.0, le=1.0)
```

**日志输出**：

```
preference.injected  user_id=123  signals=5  top_types=["cafe:0.82", "park:0.71", "mall:0.12"]
history_affinity.scored  route=route_abc  score=0.78  stops_matched=3/4
```

### Invariants

- history_affinity ∈ [0.0, 1.0]
- 冷启动时（信号数 < 3）返回 0.5
- ScoringWeights 所有维度之和 = 1.0（允许 ±0.01 浮点误差）
- PreferenceProfile 为空时不影响其他 7 维的评分

### Test Scenarios

1. **咖啡馆高频用户**：cafe 信号 value=0.82, confidence=0.9 → 路线含 2 个咖啡馆 → history_affinity ≈ 0.78
2. **冷启动**：无偏好信号 → history_affinity = 0.5
3. **混合偏好**：cafe=0.8, park=0.7, mall=0.1 → 路线含 cafe + park → history_affinity ≈ 0.75
4. **无匹配**：路线中的 place_type 都没有偏好信号 → history_affinity = 0.5
5. **权重求和**：ScoringWeights 所有字段之和 = 1.0 ± 0.01
6. **日志输出**：history_affinity 计算结果被记录到 structlog
