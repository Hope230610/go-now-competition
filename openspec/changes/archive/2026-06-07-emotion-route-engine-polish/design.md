# Design — Emotion Route Engine Polish

## 架构决策

### 决策 1：数据填充策略 — 种子脚本扩展 + LLM 批量生成

**选择**：扩展现有 seed 脚本，新增 UGC 和 EmotionProfile 种子数据

**理由**：
- 项目已有 `seed_places.py`(583行)、`seed_scenes.py`、`seed_place_scenes.py`、`seed_emotion_profiles.py` 等脚本，模式一致
- 竞赛场景只需要上海核心区域 50+ POI，无需全量数据
- UGC 特征可通过 `poi_emotion_tagging.txt` prompt 批量 LLM 生成

**备选方案**（已排除）：
- 爬虫采集点评数据 — 法律风险高，时间不够
- 手动填写 — 质量不稳定

### 决策 2：淘汰 POI 追踪 — 在 RouteOptimizer 中采集

**选择**：在 V2 pipeline 的 RouteOptimizer 阶段收集被淘汰候选及其原因

**数据流**：
```
POIUniverse.search_unified → 30+ candidates
  → ConstraintSolver 过滤 → 记录被过滤原因
  → RouteOptimizer 评分排序 → 记录未入选原因
  → Top 3 routes + eliminated_pois[]
```

**淘汰原因分类**：
- `time_exceed` — 超出时间预算
- `distance_exceed` — 超出步行距离
- `queue_risk` — 排队风险过高
- `crowd_risk` — 拥挤度过高
- `budget_exceed` — 超出预算
- `low_emotion_fit` — 情绪匹配度低
- `duplicate_scene` — 与已选 POI 场景重复

**理由**：不需要新模块，在现有 ConstraintSolver 和 RouteOptimizer 的过滤逻辑中插入日志收集即可。

### 决策 3：冷启动策略 — Intent-Driven Default Profile

**选择**：基于 ParsedIntent 动态生成临时偏好画像

**逻辑**：
```python
def build_cold_start_profile(intent: ParsedIntent) -> UserPreferenceProfile:
    # 从意图推导默认偏好
    scene_preferences = {intent.mood: 0.7}  # 情绪指向的场景
    if intent.food_required:
        scene_preferences["foodie"] = 0.6
    constraint_tendencies = {
        "budget": intent.budget_level or "moderate",
        "walk": intent.walking_preference or "normal",
        "queue": intent.queue_tolerance or "low",
    }
    return UserPreferenceProfile(scene_preferences, tag_preferences, constraint_tendencies)
```

**理由**：
- 项目已有 `preference_learning/service.py:85` 的冷启动注释，只需补全
- `route_scorer.py:291` 已返回 0.5 作为冷启动默认分数
- 不需要用户注册，device_id 即可关联

### 决策 4：前端约束 UI — 内联折叠面板

**选择**：在 RouteResult 页面添加可展开的约束配置面板

**交互设计**：
```
┌──────────────────────────────────────┐
│  ⏱ 时间预算: [2h] [3h] [4h] [自定义] │
│  🚶 步行距离: [500m] [1km] [2km]     │
│  📊 排队容忍: [不排] [短排] [都行]    │
│  🍽 美食偏好: [无所谓] [好吃的] [精致] │
│  🎯 节奏:     [慢悠悠] [正常] [紧凑]  │
│                                      │
│  [重新生成路线]                        │
└──────────────────────────────────────┘
```

**理由**：
- 不需要新页面（Beta Freeze 限制）
- `RoutePlanRequest` 已有 `constraints: ConstraintSet` 字段
- `ConstraintSet` 已有全部 6 个维度定义
- 只需前端增加表单 + 重新调用 `/routes/plan`

### 决策 5：路线反馈 — 复用现有 action intelligence 接口

**选择**：在 RouteCard 中增加显式 thumbs up/down 按钮，连接已有的 `/routes/{route_id}/feedback` 端点

**理由**：
- `submitRouteFeedback()` 已在 `apiService.ts` 中定义
- `/routes/{route_id}/feedback` 端点已实现并连接 `FeedbackService` + `PreferenceLearningService`
- 只需前端添加 UI 触发器

## 数据模型变更

无新表。所有变更在现有表上扩展种子数据。

## API 变更

无新端点。现有端点的响应 schema 微调：
- `RoutePlanResponse` 新增 `eliminated_pois: List[EliminatedPOI]`
- 新增 `EliminatedPOI` schema: `place_id, place_name, reason, reason_category`

## 组件关系

```
┌─────────────────────────────────────────────────────┐
│                    前端 (RouteResult)                │
│  ┌───────────┐  ┌───────────┐  ┌──────────────┐    │
│  │ 约束面板   │  │ 路线卡片   │  │ 反馈按钮     │    │
│  │ (新增)    │  │ (已有)    │  │ (新增)       │    │
│  └─────┬─────┘  └─────┬─────┘  └──────┬───────┘    │
│        │              │               │             │
└────────┼──────────────┼───────────────┼─────────────┘
         │              │               │
    POST /routes/plan   │         POST /routes/{id}/feedback
         │              │               │
┌────────┼──────────────┼───────────────┼─────────────┐
│        ▼              ▼               ▼             │
│  ┌───────────┐  ┌───────────┐  ┌──────────────┐    │
│  │ V2 Pipeline│  │ Response  │  │ Feedback     │    │
│  │ (已有)    │  │ +eliminated│  │ Service(已有)│    │
│  └───────────┘  └───────────┘  └──────────────┘    │
│                    后端                              │
└─────────────────────────────────────────────────────┘
```
