# Go Now — 全链路 E2E 测试方案

> 验证「情绪输入 → 推荐生成 → 行动出发 → 足迹记录」完整闭环

---

## 一、测试架构

```
测试入口 (Python httpx)
  │
  ├── Phase 1: 基础设施 ─── 设备注册 · 健康检查
  ├── Phase 2: 核心链路 ─── 分析 → 推荐 → 反馈 → 足迹
  ├── Phase 3: 发现页 ─── Feed · 附近搜索 · 卡片-地点关联
  ├── Phase 4: 行为闭环 ─── ActionSession → 出发 → 反思
  ├── Phase 5: 边界场景 ─── 无定位 · 空输入 · 危机模式
  └── Phase 6: 数据一致性 ─── 跨接口状态一致性验证
```

**运行条件：**
- Backend running on `localhost:8000`（uvicorn）
- PostgreSQL `go_now` database with seed data
- 无需前端 / 无需浏览器（纯 API 级 E2E）

**运行方式：**
```bash
cd go_now
python e2e/test_full_e2e.py
```

---

## 二、Phase 1 — 基础设施

### T1.1 设备注册

```
POST /api/v1/device/register
Body: { "device_id": "<uuid>", "platform": "web" }

期望:
  status = 200
  body.identity_id > 0
  body.user_id > 0
```

### T1.2 健康检查

```
GET /health

期望:
  status = 200
```

### T1.3 身份中间件拦截

```
GET /api/v1/user/memory/timeline  (无 X-Device-ID header)

期望:
  status = 401
  body.error.code = "MISSING_DEVICE_ID"
```

---

## 三、Phase 2 — 核心链路（情绪 → 行动 → 足迹）

这是最关键的测试阶段，验证产品核心价值闭环。

### T2.1 情绪分析 → 推荐生成

```
POST /api/v1/sessions/analyze
Header: X-Device-ID: <device_id>
Body: { "text": "今天心情有点低落，想找个人少的地方坐坐" }

期望:
  status = 200
  body.session_id 非空（UUID 格式）
  body.emotion_analysis.primary_emotion 非空
  body.emotion_analysis.intensity ∈ [1, 10]
  body.emotion_analysis.confidence ∈ [0.0, 1.0]
  body.recommendations.length >= 1
  
  对每个 recommendation_item:
    .recommendation_item_id 非空
    .title 非空
    .location_name 非空
    .activity_type 非空
    .motivation_message 非空
    .emotion_match_score ∈ [0.0, 1.0]
```

**保存 `session_id` 和第一个 `recommendation_item_id` 供后续使用。**

### T2.2 情绪分析（带定位）

```
POST /api/v1/sessions/analyze
Body: { "text": "想出去走走", "user_lat": 31.2304, "user_lng": 121.4737 }

期望:
  status = 200
  body.recommendations.length >= 1
  
  至少一个 recommendation_item 有:
    .latitude ∈ (31.0, 31.5)
    .longitude ∈ (121.0, 122.0)
    .distance_km >= 0
    .place_name 非空
```

### T2.3 反馈提交 → 足迹出现

```
# Step A: 提交反馈（表示已出门）
POST /api/v1/sessions/{session_id}/feedback
Body: {
  "recommendation_item_id": "<item_id>",
  "went_out": true,
  "satisfaction": 4,
  "mood_after": "better"
}

期望:
  status = 201
  body.acknowledged = true

# Step B: 查询时间线
GET /api/v1/user/memory/timeline?page=1&limit=10

期望:
  status = 200
  body.entries.length >= 1
  
  存在一条 entry 满足:
    .date 非空（ISO 8601）
    .emotion_before 非空
    .satisfaction = 4
    .mood_after = "better"

# Step C: 查询摘要
GET /api/v1/user/memory/summary

期望:
  status = 200
  body.total_outings >= 1
  body.last_outing 非空
  body.last_outing.satisfaction = 4
  body.last_outing.mood_after = "better"
```

### T2.4 未出门不出现在足迹中

```
# 用同一 device 做第二次分析
POST /api/v1/sessions/analyze
Body: { "text": "有点累" }

# 反馈：没出门
POST /api/v1/sessions/{session_id_2}/feedback
Body: { "recommendation_item_id": "<item_id_2>", "went_out": false, "mood_after": "same" }

# 时间线不应增加
GET /api/v1/user/memory/timeline

期望:
  body.entries.length 与 T2.3 一致（未增加）
```

### T2.5 多次出行连续记录

```
# 第三次分析 + 反馈（出门）
POST /api/v1/sessions/analyze → session_id_3
POST /api/v1/sessions/{session_id_3}/feedback → went_out=true, satisfaction=5

# 时间线应有至少 2 条
GET /api/v1/user/memory/timeline

期望:
  body.entries.length >= 2
  body.entries 按 date 降序排列（最近在前）
```

---

## 四、Phase 3 — 发现页

### T3.1 Discovery Feed 返回有效卡片

```
GET /api/v1/discovery/feed

期望:
  status = 200
  body.space_curation.length >= 1
  
  每张卡片:
    .space_type 非空
    .title 非空
    .emotion_match_reason 非空
    .tags 非空数组
```

### T3.2 Discovery Feed 带情绪参数

```
GET /api/v1/discovery/feed?emotion=fatigue&intensity=7

期望:
  body.space_curation 包含 "quiet_cafe" 或 "cozy_rest" 类型
  （疲劳 → 偏向安静/休息空间）
```

### T3.3 Discovery Feed 情绪影响卡片选择

```
# 对比 fatigue vs restlessness
GET /api/v1/discovery/feed?emotion=fatigue
GET /api/v1/discovery/feed?emotion=restlessness

期望:
  两种情绪返回的 space_type 组合不同
  fatigue 偏向: cozy_rest, quiet_cafe, slow_walk
  restlessness 偏向: slow_walk, active_outdoor, cultural_exploration
```

### T3.4 附近地点搜索

```
POST /api/v1/places/nearby
Body: { "lat": 31.2304, "lng": 121.4737, "radius_km": 5.0, "limit": 10 }

期望:
  status = 200
  body.places.length >= 1
  body.total >= 1
  
  每个 place:
    .id (int) 非空
    .public_id (UUID) 非空
    .name 非空
    .latitude ∈ (31.0, 31.5)
    .longitude ∈ (121.0, 122.0)
    .place_type 非空
    .distance_km ∈ [0, 5.0]
    .emotion_match_score ∈ [0.0, 1.0]
    .ranking_score ∈ [0.0, 1.0]
    .primary_emotion 非空
    .emotion_reason 非空
```

### T3.5 附近地点按距离排序

```
POST /api/v1/places/nearby
Body: { "lat": 31.2304, "lng": 121.4737, "radius_km": 5.0 }

期望:
  body.places 按 distance_km 升序排列
  body.places[0].distance_km <= body.places[1].distance_km
```

### T3.6 分层附近搜索

```
POST /api/v1/places/nearby/tiered
Body: { "lat": 31.2304, "lng": 121.4737 }

期望:
  status = 200
  body.close.every(p => p.distance_km < 1.0)
  body.nearby.every(p => 1.0 <= p.distance_km < 3.0)
  body.accessible.every(p => 3.0 <= p.distance_km < 5.0)
  三个层级之间无重复 place.id
```

### T3.7 卡片-地点关联（当前缺陷 — 预期失败）

```
GET /api/v1/discovery/feed

期望（当前状态 — 记录为已知缺陷）:
  ⚠ body.space_curation[*].place_id 应非空
  ⚠ body.space_curation[*].coordinates 应非空
  
  当前: 所有卡片 place_id=None, coordinates=None
  影响: 前端点击卡片无法定位到真实地点
  修复方向: feed_aggregator._get_space_curation() 需查询 PlaceEmotion 表绑定真实地点
```

### T3.8 空半径搜索

```
POST /api/v1/places/nearby
Body: { "lat": 31.2304, "lng": 121.4737, "radius_km": 0.1 }

期望:
  status = 200
  body.places.length 可能为 0 或很少（合理）
```

---

## 五、Phase 4 — 行为闭环（ActionSession）

### T4.1 创建行动会话

```
POST /api/v1/sessions/{session_id}/action
Body: {
  "place_name": "人民公园",
  "latitude": 31.2304,
  "longitude": 121.4737
}

期望:
  status = 201
  body.action_session_id 非空
  body.state = "NAVIGATING"
```

### T4.2 幂等性 — 重复创建返回已有会话

```
POST /api/v1/sessions/{session_id}/action (同一 session_id)

期望:
  status = 200（非 201）
  body.action_session_id 与 T4.1 相同
```

### T4.3 状态流转：NAVIGATING → DEPARTED → ARRIVED → REFLECTED

```
# 确认出发
PATCH /api/v1/action/{action_session_id}
Body: { "state": "DEPARTED" }
→ status = 200, body.state = "DEPARTED"

# 确认到达
PATCH /api/v1/action/{action_session_id}
Body: { "state": "ARRIVED" }
→ status = 200, body.state = "ARRIVED"

# 提交反思
POST /api/v1/action/{action_session_id}/reflection
Body: { "text": "散步了一会儿，心情好多了" }
→ status = 200
```

### T4.4 放弃行动

```
# 新建一个 action session
POST /api/v1/sessions/{session_id_3}/action → action_session_id_2

# 放弃
PATCH /api/v1/action/{action_session_id_2}
Body: { "state": "ABANDONED" }
→ status = 200, body.state = "ABANDONED"
```

### T4.5 非法状态转换

```
PATCH /api/v1/action/{action_session_id}
Body: { "state": "ARRIVED" }  # 当前已是 REFLECTED（终态）

期望:
  status = 4xx（非法转换）
```

### T4.6 查询进行中的行动

```
GET /api/v1/action/reentry/current

期望:
  status = 200
  body 是数组（可能为空，取决于是否还有未完成的 action）
```

---

## 六、Phase 5 — 边界场景

### T5.1 空输入拒绝

```
POST /api/v1/sessions/analyze
Body: { "text": "" }

期望:
  status = 4xx（验证失败，min_length=1）
```

### T5.2 超长输入拒绝

```
POST /api/v1/sessions/analyze
Body: { "text": "<10001 字符>" }

期望:
  status = 4xx 或自定义错误
```

### T5.3 无定位的城市级推荐

```
POST /api/v1/sessions/analyze
Body: { "text": "今天好累" }  # 无 user_lat/user_lng

期望:
  status = 200
  body.recommendations.length >= 1
  （降级为城市级推荐，不应报错）
```

### T5.4 无效 session_id

```
POST /api/v1/sessions/00000000-0000-0000-0000-000000000000/feedback
Body: { "recommendation_item_id": "fake", "went_out": true }

期望:
  status = 4xx（SessionNotFoundError）
```

### T5.5 无效 feedback_action

```
POST /api/v1/sessions/{session_id}/recommendations/{item_id}/feedback
Body: { "feedback_action": "invalid_action" }

期望:
  status = 4xx（ValidationError）
```

### T5.6 地点搜索超出范围

```
POST /api/v1/places/nearby
Body: { "lat": 0.0, "lng": 0.0, "radius_km": 0.5 }  # 几内亚湾，无数据

期望:
  status = 200
  body.places = []
  body.total = 0
```

### T5.7 Discovery Feed 无数据时的优雅降级

```
GET /api/v1/discovery/feed

期望:
  status = 200
  body.space_curation 是数组（可能为空）
  不应抛 500
```

### T5.8 Memory Timeline 空用户

```
# 注册全新 device
POST /api/v1/device/register → new_device_id

GET /api/v1/user/memory/timeline
Header: X-Device-ID: new_device_id

期望:
  status = 200
  body.entries = []
  body.has_more = false
```

---

## 七、Phase 6 — 数据一致性

### T6.1 分析→反馈→足迹数据一致性

```
# 完整链路
analyze → session_id, item_id
feedback → went_out=true, satisfaction=3, mood_after="same"
timeline → 查找匹配的 entry

验证:
  timeline entry.date 在 feedback 提交时间的 ±5 秒内
  timeline entry.satisfaction = 3
  timeline entry.mood_after = "same"
  timeline entry.emotion_before = analyze 返回的 primary_emotion
```

### T6.2 Summary 与 Timeline 一致性

```
GET /user/memory/summary → total_outings = N
GET /user/memory/timeline → entries.length = M

验证:
  N == M（summary 的总数等于 timeline 的条目数）
```

### T6.3 Recommendation 反馈状态更新

```
# 反馈前
GET /api/v1/sessions/{session_id}/feedback/timeline
→ 无 feedback_submitted 事件

# 反馈后
POST /api/v1/sessions/{session_id}/feedback ...

# 再查
GET /api/v1/sessions/{session_id}/feedback/timeline
→ 存在 feedback_submitted 事件，event_data 包含 went_out=true
```

### T6.4 收藏功能

```
# 收藏一个地点
POST /api/v1/sessions/{session_id}/collections
Body: { "place_id": 1 }
→ status = 201

# 查询收藏
GET /api/v1/user/collections
→ body 包含 place_id=1 的记录

# 删除收藏
DELETE /api/v1/sessions/{session_id}/collections/{collection_id}
→ status = 200

# 确认已删除
GET /api/v1/user/collections
→ body 不包含该记录
```

---

## 八、已知缺陷清单（测试中标记为 EXPECTED FAILURE）

| ID | 缺陷 | 影响 | 测试用例 |
|----|------|------|---------|
| D-1 | Discovery 卡片无 `place_id`/`coordinates` | 点击卡片无法定位真实地点 | T3.7 |
| D-2 | 种子数据 `city_id` 缺失（已修复） | 附近搜索返回空 | T3.4 |
| D-3 | `get_completed_outings` 返回 Row 元组（已修复） | 足迹页 500 | T2.3 |
| D-4 | `action_sessions.updated_at` migration NOT NULL vs model nullable | 创建 ActionSession 失败 | T4.1 |

---

## 九、测试执行统计模板

```
Phase 1 - 基础设施:    __/__ passed
Phase 2 - 核心链路:    __/__ passed
Phase 3 - 发现页:      __/__ passed
Phase 4 - 行为闭环:    __/__ passed
Phase 5 - 边界场景:    __/__ passed
Phase 6 - 数据一致性:  __/__ passed
─────────────────────────────────
Total:                 __/__ passed
Known failures:        __
Unexpected failures:    __
```

---

## 十、实现指引

### 代码结构

```
e2e/
├── test_full_e2e.py          # 主入口，串联所有 Phase
├── helpers.py                # HTTP client, device registration, common assertions
├── fixtures/
│   └── shanghai_coords.json  # 测试坐标集
└── results/                  # 测试结果输出目录
```

### 关键实现模式

```python
# 每个 Phase 是一个函数，接收 shared context（device_id, session_id 等）
# Phase 之间通过 context 传递状态

class TestContext:
    device_id: str
    session_id: str | None = None
    recommendation_item_id: str | None = None
    action_session_id: str | None = None

def phase_1_infrastructure(ctx: TestContext) -> TestResult: ...
def phase_2_core_chain(ctx: TestContext) -> TestResult: ...
def phase_3_discovery(ctx: TestContext) -> TestResult: ...
def phase_4_action_lifecycle(ctx: TestContext) -> TestResult: ...
def phase_5_edge_cases(ctx: TestContext) -> TestResult: ...
def phase_6_consistency(ctx: TestContext) -> TestResult: ...

# 主入口
def main():
    ctx = TestContext(device_id=str(uuid.uuid4()))
    results = []
    for phase_fn in [phase_1, phase_2, ..., phase_6]:
        results.append(phase_fn(ctx))
    print_summary(results)
```

### 超时与重试

| 操作 | 超时 | 原因 |
|------|------|------|
| 设备注册 | 5s | 简单写入 |
| 情绪分析 | 120s | 调用 Gemini API |
| 其他读写 | 15s | 纯数据库操作 |

### CI 集成

```yaml
# .github/workflows/e2e-full.yml
- name: Run Full E2E
  run: |
    cd backend && python -m uvicorn app.main:app --port 8000 &
    sleep 5
    python e2e/test_full_e2e.py
    kill %1
```
