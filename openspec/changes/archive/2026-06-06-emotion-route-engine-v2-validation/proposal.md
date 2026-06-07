## Why

Route Engine V2（EmotionRouteGraph + ConstraintSolver + RouteOptimizer）已实现并上线，但缺乏系统化证据证明其推荐质量优于场景推荐基线。评审无法判断系统是否真正"智能"——需要可量化的验证框架来回答：路线是否更优、推荐是否可信、用户是否更愿意出发。

## What Changes

- **新增 Validation Framework**（`backend/app/validation/`）：6 个验证模块，覆盖路线质量、UGC 抽取准确率、偏好学习收敛性、AB 对比、城市 POI 覆盖率
- **新增 Benchmark Suite**：≥100 标准测试用例，覆盖 5 大典型场景（下班解压、情侣约会、独处发呆、游客探索、雨天应急）
- **Critical Fix Sprint**：修复 C1/C2/C4/C6 四个影响演示的已知问题
- 不修改现有 Route Engine / Emotion Engine 逻辑，不引入新数据库或新依赖

## Capabilities

### New Capabilities
- `validation-benchmarks`: 标准化路线测试用例集（≥100 cases），定义输入场景、约束条件、期望输出结构
- `route-quality-evaluator`: 路线质量自动评估器，4 维度评分（emotion_fit / constraint_fit / diversity / ugc_alignment）
- `ugc-extraction-truth`: UGC 抽取准确率验证框架，标准答案集 + Precision/Recall/F1 计算
- `preference-learning-replay`: 偏好学习回放引擎，模拟 30 次连续选择验证 Profile 收敛
- `route-ab-framework`: V1 vs V2 路线 AB 对比框架，量化路线质量 / 约束满足率 / 完成率差异
- `city-poi-validation`: 多城市 POI 覆盖率验证（深圳/广州/上海/北京/杭州）

### Modified Capabilities
（无现有 spec 的需求变更）

## Impact

**新增代码**: `backend/app/validation/` 整个目录（6 子模块）、`backend/tests/validation/` 测试集
**修复代码**: C1/C2/C4/C6 涉及的现有服务文件（待诊断确认）
**依赖**: 无新外部依赖，仅使用现有 Route Optimizer / UGC Extractor / Preference Learning / Feedback Service
**数据库**: 无 Schema Migration，验证数据使用 JSON 文件 + 内存计算
**API**: 可选新增 `GET /api/v1/validation/report` 端点输出验证报告
