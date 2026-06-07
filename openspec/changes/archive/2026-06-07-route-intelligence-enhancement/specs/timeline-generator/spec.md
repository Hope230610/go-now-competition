## Capability: timeline-generator

将路线的分钟偏移转换为可执行的真实时间线。

### Behavior

**RouteTimelineGenerator**：

新增 `backend/app/services/route_planner/timeline_generator.py`。

输入：
- `departure_time: datetime` — 出发时间
- `stops: list[RouteStop]` — 路线停靠点（含 `estimated_arrival_minutes`、`estimated_dwell_minutes`）
- `legs: list[RouteLeg]` — 路线段（含 `estimated_walk_minutes`、`distance_meters`）

输出：
- `timeline: list[TimelineEntry]` — 每个停靠点的真实时间信息

```python
class TimelineEntry(BaseModel):
    place_name: str
    stop_type: str
    arrival_time: str          # "17:30"
    leave_time: str            # "18:15"
    dwell_minutes: int         # 45
    travel_from_previous: str | None  # "步行 8 分钟"
    distance_from_previous: str | None  # "650m"
    closing_soon: bool = False
```

**计算逻辑**：

```
current = departure_time
for i, stop in enumerate(stops):
    walk_minutes = legs[i-1].estimated_walk_minutes if i > 0 else 0
    current += timedelta(minutes=walk_minutes)
    arrival = current
    leave = current + timedelta(minutes=stop.estimated_dwell_minutes)
    timeline.append(TimelineEntry(
        arrival_time=arrival.strftime("%H:%M"),
        leave_time=leave.strftime("%H:%M"),
        ...
    ))
    current = leave
```

**RoutePlanResponse 变更**：

```python
timeline: list[dict] | None = Field(default=None, description="Executable timeline")
departure_time: str | None = Field(default=None, description="Departure time HH:MM")
```

**RecoveryRouteGenerator 集成**：

在 Step 7（Narrative Assembly）之后新增 Step 8：
```python
timeline = RouteTimelineGenerator.generate(
    departure_time=request.departure_time or datetime.now(),
    stops=scored_routes[0].stops,
    legs=scored_routes[0].legs,
)
```

### Invariants

- `arrival_time` 和 `leave_time` 格式为 "HH:MM"
- 每个 TimelineEntry 的 `arrival_time` 晚于前一个的 `leave_time`
- `travel_from_previous` 第一个 stop 为 `None`
- Timeline 的总时长不超过 `RoutePlanRequest.time_budget_minutes`

### Test Scenarios

1. **基本时间线**：departure=17:00, 3 stops → 17:00 到达, 17:45 离开, 18:00 到达...
2. **步行时间**：leg.walk_minutes=8 → travel_from_previous="步行 8 分钟"
3. **距离展示**：leg.distance=650m → "650m"
4. **无 legs**：单 stop → travel_from_previous=None
5. **时间溢出**：timeline 总时长 > time_budget → 日志警告
