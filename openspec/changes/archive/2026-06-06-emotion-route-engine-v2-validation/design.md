## Context

Go Now 的 Route Engine V2 已实现完整 pipeline（EmotionRouteGraph → POIUniverse → ConstraintSolver → RouteOptimizer），但缺乏系统化验证框架来量化其推荐质量。当前项目进度约 83%，核心引擎已完成，下一阶段目标是**证明系统优于普通推荐系统**，而非继续增加功能。

现有模块依赖关系：
- `RouteOptimizer` 输出 `ScoredRoute`（6 维评分）
- `UGCExtractor` 输出 `UGCFeatureVector`（6 维特征）
- `PreferenceLearningService` 通过 EMA 更新 `UserPreferenceProfile`
- `FeedbackService` 记录 `RouteEvent` 行为事件
- `ConstraintSolver` 评估 4 维约束（time/walk/budget/queue）

所有验证模块将作为**只读消费者**接入上述服务，不修改任何现有逻辑。

## Goals / Non-Goals

**Goals:**
- 建立 ≥100 标准 benchmark cases 覆盖 5 大典型场景
- 实现 Route Quality Evaluator 自动评分（4 维度）
- 验证 UGC 抽取准确率（Precision/Recall/F1）
- 验证偏好学习 Profile 收敛性（30 次回放）
- 实现 V1 vs V2 路线 AB 对比框架
- 验证 5 个城市 POI 覆盖率
- 修复 C1/C2/C4/C6 四个影响演示的 critical issues

**Non-Goals:**
- 不重写 Route Engine 或 Emotion Engine
- 不引入新数据库或新的外部依赖
- 不修改现有 API 行为
- 不实现生产级 AB 测试流量分配（仅离线对比）
- 不构建实时监控 dashboard

## Decisions

### D1: 验证框架采用离线批处理模式

**选择**: 所有验证模块以 Python 脚本/测试形式运行，输出 JSON 报告。

**替代方案**: 构建在线验证 API 端点。
**理由**: 当前阶段是竞赛/答辩验证，不需要实时验证。离线模式更简单、更可控、不增加运行时开销。可选暴露一个 `GET /api/v1/validation/report` 端点读取最新报告。

### D2: Benchmark Case 存储为 JSON 文件

**选择**: `backend/app/validation/benchmarks/cases/` 下按场景分目录存储 JSON 文件。

**替代方案**: 存入 PostgreSQL。
**理由**: 测试用例是静态数据，JSON 文件便于版本控制、review 和手动编辑。无并发写入需求。

### D3: Route Quality Evaluator 复用现有 RouteOptimizer 的评分维度

**选择**: Evaluator 直接调用 `RouteOptimizer._compute_scores()` 的逻辑，额外增加 diversity 和 ugc_alignment 维度。

**理由**: 避免评分逻辑重复，保证验证与生产评分一致。将评分提取为可复用函数。

### D4: UGC Truth Set 采用人工标注 + LLM 辅助混合方案

**选择**: 预标注 50 条标准答案，LLM 抽取后与标准答案对比计算指标。

**理由**: 纯人工标注成本过高，纯 LLM 标注无法验证 LLM 自身。混合方案平衡成本与可信度。

### D5: Preference Replay 在内存中模拟，不写入数据库

**选择**: 创建 `PreferenceLearningService` 的内存包装器，模拟 30 次事件序列，观察 profile 变化。

**理由**: 回放测试需要可重复性，数据库写入会引入不确定性。内存模式也更快。

### D6: AB Framework 采用离线固定用例对比

**选择**: 对同一组 benchmark cases 分别跑 V1 和 V2 pipeline，对比输出质量指标。

**替代方案**: 在线流量分割。
**理由**: 离线对比更可控、可重复，且不需要真实用户流量。适合答辩场景的可证明性。

### D7: Critical Fix Sprint 独立于验证框架

**选择**: C1/C2/C4/C6 修复作为独立任务，不影响验证模块代码。

**理由**: 修复是 bug fix，验证是新功能，解耦可并行开发。

## Risks / Trade-offs

**[Risk] Benchmark Cases 覆盖不足** → 初期目标 100 cases，按 5 场景各 20 例分配。后续可扩展。场景覆盖比数量更重要。

**[Risk] UGC Truth Set 标注偏差** → 使用 3 人交叉标注 + Cohen's Kappa 一致性检查。低一致性条目标记为"争议项"单独处理。

**[Risk] 离线验证无法反映真实用户行为** → AB Framework 仅验证"推荐质量"，不验证"用户是否真的出发"。后者需要 Beta Funnel 数据（已有独立 dashboard）。

**[Risk] Preference Replay 的模拟事件序列可能不代表真实分布** → 使用 FeedbackService 中已有真实事件的分布作为参考，而非完全随机生成。

**[Risk] 城市验证依赖 Amap API 可用性** → POI 覆盖率测试使用 seed 数据 + Amap 实时查询双模式。API 不可用时降级为 seed-only 覆盖率。

## Migration Plan

无需 migration。所有模块为新增代码，不修改数据库 schema，不修改现有 API 行为。

部署步骤：
1. 合并 validation 模块代码
2. 运行 benchmark suite 生成基线报告
3. 修复 C1/C2/C4/C6
4. 重新运行验证，对比修复前后指标
