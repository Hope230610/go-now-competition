## Context

当前系统有完整的 Emotion → Scene → POI → Route pipeline，评分优化目标是 Route Quality Score（6维加权）。但产品核心目标是促使用户实际出门（Departure Probability），而非路线质量本身。

现有基础设施：
- `route_events` 表：append-only 事件日志（route_view/route_select/route_start/poi_arrive/route_complete/route_abort）
- `FeedbackService`：事件记录 + 幂等 + 历史查询
- `PreferenceLearningService`：EMA 偏好更新
- `RouteOptimizer`：6维评分，返回 Top-3 路线
- `UserPreferenceProfile`：scene_preferences + constraint_tendencies

约束：
- 禁止引入 ML 训练、向量数据库、Redis、消息队列
- 禁止重构已有 Route Planner
- 采用 Feature Flag 渐进上线
- 第一版纯规则模型，Strategy Pattern 支持未来 ML 替换

## Goals / Non-Goals

**Goals:**
- 建立路线生命周期追踪（生成→接受→开始→完成/放弃）
- 实现 Departure Predictor（规则模型），输出 0~1 出门概率
- 实现 BehaviorInsightEngine，分析行为模式
- 实现 ActionProfile 用户分类
- 扩展 RouteOptimizer FinalScore = RouteScore × 0.6 + DepartureProbability × 0.4
- 形成 Feedback → Memory → Pattern → Profile → Future Recommendation 闭环

**Non-Goals:**
- 不训练 ML 模型
- 不引入新的外部依赖
- 不修改现有 Route Planner 核心逻辑
- 不实现实时推荐（异步学习，下次推荐生效）

## Decisions

### D1: RouteMemory 作为派生视图而非独立存储

**决定**: RouteMemory 不新建独立表，而是从 `route_events` 聚合计算。

**理由**:
- `route_events` 已记录所有生命周期事件，新增表会造成数据重复
- RouteMemory 的字段（accepted_at, started_at, completed_at, abandoned_at）都是事件时间戳的投影
- 通过 `RouteMemoryService.materialize(user_id, route_id)` 实时聚合，避免同步问题

**实现**:
```python
class RouteMemory:
    user_id: str
    route_id: str
    emotion: str
    goal: str
    scene: str
    route_features: dict       # 从 RouteOptimizer 的输出提取
    generated_at: datetime
    accepted_at: datetime | None   # route_select 事件时间
    started_at: datetime | None    # route_start 事件时间
    completed_at: datetime | None  # route_complete 事件时间
    abandoned_at: datetime | None  # route_abort 事件时间
    feedback_score: float | None
    travel_time: int | None        # started_at → completed_at 分钟数
    stay_duration: int | None      # 总停留分钟数
    completion_rate: float         # poi_arrive 数 / 总 POI 数
```

**备选方案**: 新建 `route_memories` 表。优点是查询快；缺点是数据重复、需要同步机制。第一版先用派生视图，当 route_events 超过 10 万条时再考虑物化表。

### D2: DeparturePredictor 采用 Strategy Pattern

**决定**: 定义 `DeparturePredictor` 抽象接口，第一版实现 `RuleBasedPredictor`。

```python
class DeparturePredictor(ABC):
    @abstractmethod
    def predict(self, context: PredictionContext) -> float:
        """返回 0~1 出门概率"""
        ...

class PredictionContext:
    emotion: str
    goal: str
    scene: str
    route_features: dict
    user_preferences: dict
    historical_behavior: ActionProfile | None
    time_of_day: datetime
    weather: str | None

class RuleBasedPredictor(DeparturePredictor):
    # 基于规则链计算
    ...
```

**理由**:
- 第一版不需要 ML，规则模型可解释、可调试
- Strategy Pattern 让未来替换为 ML 模型只需新增一个实现类
- 规则模型的因子：用户历史接受率、情绪-场景匹配度、时间适宜度、天气影响

**规则模型计算公式**:
```
departure_probability = (
    user_accept_rate × 0.35 +
    emotion_scene_match × 0.25 +
    time_fitness × 0.20 +
    weather_factor × 0.10 +
    route_complexity_factor × 0.10
)
```

各因子说明：
- `user_accept_rate`: 用户历史 route_select / route_view 比率，无历史时为 0.5
- `emotion_scene_match`: 路线场景与用户当前情绪的匹配度（复用 EmotionRouteGraph 的 confidence）
- `time_fitness`: 当前时间是否适合出行（9:00-18:00 为 1.0，18:00-21:00 为 0.8，21:00-9:00 为 0.4）
- `weather_factor`: 晴天 1.0，多云 0.8，小雨 0.5，大雨 0.2，未知 0.7
- `route_complexity_factor`: POI 数量 2-3 个为 1.0，4 个为 0.8，5+ 为 0.6（越复杂越难出门）

### D3: ActionProfile 分类规则

**决定**: 基于历史行为数据将用户分为四类，使用简单阈值规则。

```python
class ActionArchetype(Enum):
    LOW_ACTION = "low_action"         # 接受率 < 30%，完成率 < 50%
    HESITANT = "hesitant"             # 接受率 30-60%，经常查看但不行动
    EXPLORER = "explorer"             # 接受率 > 60%，完成率 < 60%，喜欢尝试
    EXECUTOR = "executor"             # 接受率 > 60%，完成率 > 60%
```

分类依据：
- `accept_rate = route_select_count / route_view_count`
- `completion_rate = route_complete_count / route_start_count`
- `start_rate = route_start_count / route_select_count`

冷启动：无历史数据时归类为 HESITANT（保守策略）。

### D4: FinalScore 扩展方式

**决定**: 在 `RouteOptimizer` 的 `optimize()` 返回结果中，增加 `departure_probability` 和 `final_score` 字段，不修改 `route_score` 本身。

```python
class ScoredRoute:
    route_score: float            # 原 6 维评分，不变
    departure_probability: float  # 新增，来自 DeparturePredictor
    final_score: float            # = route_score × 0.6 + departure_probability × 0.4
```

排序使用 `final_score`，但保留 `route_score` 供前端展示。

**权重可配置**: 通过 `RouteOptimizationConfig` Pydantic 模型：
```python
class RouteOptimizationConfig:
    quality_weight: float = 0.6
    departure_weight: float = 0.4
    action_intelligence_enabled: bool = False  # Feature Flag
```

### D5: BehaviorInsightEngine 设计

**决定**: 纯计算模块，从 RouteMemory 列表中提取模式。

```python
class BehaviorPattern:
    total_routes_viewed: int
    total_routes_accepted: int
    total_routes_started: int
    total_routes_completed: int
    total_routes_abandoned: int
    accept_rate: float
    start_rate: float
    completion_rate: float
    avg_completion_rate: float           # 平均路线完成度
    peak_action_hours: list[int]         # 最常出门的小时
    preferred_scenes: list[str]          # 最常接受的场景
    abandonment_triggers: list[str]      # 放弃原因关键词
    streak_current: int                  # 连续出门天数
    streak_longest: int                  # 最长连续出门天数
```

### D6: Learning Pipeline 数据流

```
Feedback Event (route_select/route_start/route_complete/route_abort)
    ↓
RouteMemoryService.materialize() → 从 route_events 聚合 RouteMemory
    ↓
BehaviorInsightEngine.analyze() → BehaviorPattern
    ↓
ActionProfileClassifier.classify() → ActionArchetype
    ↓
DeparturePredictor.predict() → departure_probability（注入 RouteOptimizer）
    ↓
RouteOptimizer.optimize() → FinalScore（排序依据）
```

**异步 vs 同步**: Learning Pipeline 中，RouteMemory 聚合和 BehaviorPattern 计算在推荐请求时同步执行（数据量小，<1ms）。ActionProfile 更新也在同步流程中。不需要异步队列。

### D7: Feature Flag 机制

```python
# backend/app/core/config.py
ACTION_INTELLIGENCE_ENABLED: bool = False
```

当 `ACTION_INTELLIGENCE_ENABLED=False` 时：
- `/route-actions/*` 端点返回 404
- RouteOptimizer 使用原 route_score 排序（final_score = route_score）
- DeparturePredictor 不调用

当 `ACTION_INTELLIGENCE_ENABLED=True` 时：
- 全部新功能启用
- FinalScore = route_score × 0.6 + departure_probability × 0.4

## Risks / Trade-offs

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 冷启动无历史数据 | DeparturePredictor 和 ActionProfile 无法有效工作 | 默认值策略：accept_rate=0.5，archetype=HESITANT |
| route_events 数据量增长 | materialize() 性能下降 | 设计时预留物化表迁移路径，监控查询耗时 |
| FinalScore 权重 0.6/0.4 是否最优 | 可能导致低质量但高出门率的路线排在前面 | 权重可配置，通过 A/B 测试调优 |
| 规则模型预测精度有限 | departure_probability 可能不准确 | Strategy Pattern 支持未来替换为 ML 模型 |
| Feature Flag 关闭时的代码路径 | 新代码未被测试 | 单元测试覆盖两种 Flag 状态 |

## Migration Plan

1. Alembic 迁移：新建 `action_profiles` 表（如果需要持久化 ActionProfile）
2. Feature Flag 默认关闭
3. 开发环境开启 Flag 进行集成测试
4. 收集足够数据后逐步开启生产环境
5. 回滚策略：关闭 Feature Flag 即可回退到原行为

## Open Questions

1. ActionProfile 是否需要持久化到数据库，还是每次从 route_events 实时计算？（建议：实时计算，数据量小时无需持久化）
2. FinalScore 权重 0.6/0.4 是否需要通过配置文件管理，还是环境变量即可？（建议：环境变量，简单可控）
