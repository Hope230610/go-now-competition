## 1. Feature Flag 基础设施

- [x] 1.1 在 backend/app/core/config.py 中新增 ACTION_INTELLIGENCE_ENABLED 环境变量（默认 False）
- [x] 1.2 创建 backend/app/services/action_intelligence/__init__.py 模块入口
- [x] 1.3 创建 backend/app/services/action_intelligence/feature_flag.py，封装 Flag 检查逻辑

## 2. 数据模型层

- [x] 2.1 创建 backend/app/services/action_intelligence/models.py，定义 RouteMemory Pydantic 模型
- [x] 2.2 定义 PredictionContext Pydantic 模型
- [x] 2.3 定义 ActionSuccessScore Pydantic 模型及加权计算方法
- [x] 2.4 定义 BehaviorPattern Pydantic 模型
- [x] 2.5 定义 ActionArchetype 枚举
- [x] 2.6 定义 ActionProfile Pydantic 模型
- [x] 2.7 定义 RouteOptimizationConfig Pydantic 模型含权重之和校验

## 3. RouteMemory 服务

- [x] 3.1 创建 backend/app/services/action_intelligence/route_memory.py，实现 RouteMemoryService
- [x] 3.2 实现 materialize(user_id, route_id) 方法
- [x] 3.3 实现 list_memories(user_id, limit=50) 方法
- [x] 3.4 实现 route_features 提取逻辑

## 4. ActionSuccessScore 服务

- [x] 4.1 创建 backend/app/services/action_intelligence/action_success.py，实现 ActionSuccessCalculator
- [x] 4.2 实现 calculate(memories) -> ActionSuccessScore 方法
- [x] 4.3 实现 accept_rate 计算
- [x] 4.4 实现 start_rate 计算
- [x] 4.5 实现 completion_rate 计算
- [x] 4.6 实现 stay_duration_factor 归一化
- [x] 4.7 实现 feedback_factor 归一化
- [x] 4.8 实现加权 final_score 计算

## 5. BehaviorInsightEngine

- [x] 5.1 创建 backend/app/services/action_intelligence/behavior_insights.py
- [x] 5.2 实现 analyze(memories) -> BehaviorPattern 方法
- [x] 5.3 实现 accept_rate / start_rate / completion_rate / avg_completion_rate 计算
- [x] 5.4 实现 peak_action_hours 统计
- [x] 5.5 实现 preferred_scenes 统计
- [x] 5.6 实现 abandonment_triggers 提取
- [x] 5.7 实现 streak_current / streak_longest 连续出行天数计算

## 6. ActionProfileClassifier

- [x] 6.1 创建 backend/app/services/action_intelligence/action_profile.py
- [x] 6.2 实现 classify(pattern) -> ActionArchetype 方法
- [x] 6.3 实现冷启动逻辑
- [x] 6.4 实现 build_profile(user_id) -> ActionProfile 方法

## 7. DeparturePredictor

- [x] 7.1 创建 backend/app/services/action_intelligence/departure_predictor.py
- [x] 7.2 实现 RuleBasedPredictor 五因子加权
- [x] 7.3 实现 time_fitness 因子
- [x] 7.4 实现 weather_factor 因子
- [x] 7.5 实现 route_complexity_factor 因子
- [x] 7.6 实现 ActionArchetype 权重适配逻辑

## 8. RouteOptimizer 扩展

- [x] 8.1 修改 ScoredRoute 模型中新增 departure_probability 和 quality_score 字段
- [x] 8.2 在 optimize() 方法中注入 DeparturePredictor 调用
- [x] 8.3 实现 final_score 计算
- [x] 8.4 修改 Top-3 选择逻辑，基于 final_score 排序
- [x] 8.5 实现 Feature Flag 控制

## 9. API 端点

- [x] 9.1 创建 POST /route-actions/start 端点
- [x] 9.2 实现 POST /route-actions/complete 端点
- [x] 9.3 实现 POST /route-actions/abandon 端点
- [x] 9.4 实现 GET /users/action-profile 端点
- [x] 9.5 实现 GET /users/action-insights 端点
- [x] 9.6 在 __init__.py 中注册新路由

## 10. Learning Pipeline 集成

- [x] 10.1 创建 learning_pipeline.py
- [x] 10.2 实现 process_event 方法
- [x] 10.3 在 action_routes.py 中集成 LearningPipeline
- [x] 10.4 在 /routes/plan 端点中注入 DeparturePredictor 和 ActionProfile 加载逻辑

## 11. 前端扩展

- [x] 11.1 在 go_now_frontend/src/services/apiService.ts 中新增 startRoute / completeRoute / abandonRoute / getActionProfile / getActionInsights 客户端函数
- [x] 11.2 在 RouteCard 组件中展示 departure_probability
- [x] 11.3 在 RouteCompareView 中新增 departure_probability 对比维度

## 12. 测试

- [x] 12.1 为 RuleBasedPredictor 编写单元测试
- [x] 12.2 为 ActionSuccessCalculator 编写单元测试
- [x] 12.3 为 BehaviorInsightEngine 编写单元测试
- [x] 12.4 为 ActionProfileClassifier 编写单元测试
- [x] 12.5 为 RouteOptimizationConfig 编写单元测试
- [x] 12.6 为 RouteOptimizer FinalScore 扩展编写单元测试
