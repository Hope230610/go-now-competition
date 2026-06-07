## Capability: constraint-solving

在候选检索阶段接入营业时间过滤、天气适配过滤。

### Behavior

**营业时间过滤**：

`CandidateRetriever.retrieve_candidates()` 新增 `departure_time` 参数。

过滤逻辑：
1. 解析 `Place.open_hours` JSONB（格式：`{"mon": "09:00-22:00", "tue": "09:00-22:00", ...}`）
2. 根据 `departure_time` 的星期几查找当天营业时间
3. 计算该 POI 的预期到达时间（`departure_time` + 行程中的累计分钟数）
4. 若预期到达时间在营业时间之外 → 排除
5. 若预期到达时间在关门前 30 分钟内 → 标记 `closing_soon=true`（软标记，不排除但降低权重）

**天气适配过滤**：

`Scene.weather_suitability` 字段（JSONB，如 `["any"]` 或 `["sunny", "cloudy"]`）。

过滤逻辑：
1. 获取当前天气（从请求中的 `weather` 字段，或默认 `any`）
2. 若 Scene 的 `weather_suitability` 不包含当前天气 → 乘以 0.3 衰减系数
3. 不直接排除（避免恶劣天气下无推荐）

**RoutePlanRequest 变更**：

```python
departure_time: datetime | None = Field(default=None, description="Planned departure time")
weather: str | None = Field(default=None, description="Current weather: sunny/cloudy/rainy/hot/cold")
```

### Invariants

- 营业时间过滤是硬过滤（已关门 POI 不进入候选池）
- 天气适配是软过滤（衰减不排除）
- `open_hours` 为空的 POI 不被过滤（假设全天营业）
- `departure_time` 为空时使用 `datetime.now()`

### Test Scenarios

1. **已关门**：open_hours={"mon": "09:00-18:00"}, departure_time=22:00 → 排除
2. **即将关门**：open_hours={"mon": "09:00-18:00"}, arrival_time=17:40 → 标记 closing_soon
3. **全天营业**：open_hours=null → 不过滤
4. **雨天户外**：weather=rainy, scene.weather_suitability=["sunny"] → 衰减 0.3
5. **雨天室内**：weather=rainy, scene.weather_suitability=["any"] → 不衰减
6. **默认时间**：departure_time=None → 使用当前时间
