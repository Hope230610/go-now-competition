## Why

当前系统优化目标是 Route Score（路线质量评分），但产品核心目标是 Departure Probability（用户实际出门概率）。路线评分高不代表用户会出门。系统缺少从"推荐"到"行动"的转化层：不知道哪些推荐真正促使用户行动，无法从历史行为中学习，也无法根据用户行动模式调整推荐策略。

## What Changes

- 新增 RouteMemory 模型，记录路线从生成到完成/放弃的完整生命周期事件
- 新增 DeparturePredictor（Strategy Pattern），基于历史行为预测用户出门概率
- 新增 ActionSuccessScore，定义路线行动转化率的量化模型
- 新增 BehaviorInsightEngine，分析行为模式（接受/拒绝/中途放弃/完成）
- 新增 ActionProfile，将用户分为低行动/犹豫/探索/执行型四类
- 扩展 RouteOptimizer，FinalScore = RouteScore × 0.6 + DepartureProbability × 0.4
- 新增 Learning Pipeline，形成 Feedback → Memory → Pattern → Profile → Future Recommendation 闭环
- 新增 5 个 API 端点：route-actions/{start,complete,abandon}、users/action-profile、users/action-insights

## Capabilities

### New Capabilities
- `departure-predictor`: 基于历史行为预测用户出门概率，Strategy Pattern 设计，第一版规则模型，支持未来 ML 替换
- `route-memory`: 路线生命周期事件模型，记录从生成到完成/放弃的完整时间线和状态转换
- `action-success-scoring`: 路线行动转化率量化模型，基于 accept/start/completion/repeat/stay/feedback 六因子
- `behavior-insights`: 行为模式分析引擎，输出 BehaviorPattern 结构化模型
- `action-profile`: 用户行动画像，基于行为模式将用户分类并驱动推荐策略调整
- `action-intelligence-api`: 新增路线行动 API 端点（start/complete/abandon/profile/insights）

### Modified Capabilities
- `route-optimizer`: 扩展 FinalScore 计算公式，整合 DepartureProbability，权重可配置
- `route-feedback-engine`: 扩展事件模型，新增 route_memory 写入链路

## Impact

- **新增代码**: backend/app/services/action_intelligence/（约 6 个模块）
- **新增模型**: route_memories 表、action_profiles 表
- **新增 API**: 5 个端点（不破坏现有端点）
- **修改代码**: RouteOptimizer.optimize() 返回值扩展、route_feedback 事件流扩展
- **Feature Flag**: ACTION_INTELLIGENCE_ENABLED，默认关闭，渐进上线
- **依赖**: 无新增外部依赖，纯规则模型
- **兼容性**: 现有 Route Planner、PreferenceLearning、FeedbackSystem 均不修改核心逻辑，仅通过适配层接入
