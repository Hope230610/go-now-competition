## Context

P2 三个后端模块（user-behavior-events、place-emotion-tags、recommendation-feedback）代码已全部完成，覆盖 model → schema → repository → service → API → test 全链路，共 ~55 个测试用例。所有文件处于 untracked 状态，未合入主分支。Migration 013 已编写但未执行。项目处于 Product Validation + Ignition 阶段，架构冻结。

## Goals / Non-Goals

**Goals:**
- 验证 P2 三个模块的测试全部通过，无回归
- 验证 Alembic migration 013 可正确执行
- 将所有 P2 代码合入主分支
- 启动服务验证 6 个新端点运行时行为正确
- 确认 API 路由注册完整

**Non-Goals:**
- 不新增任何功能代码
- 不修改已有 spec 定义的行为
- 不部署到生产环境
- 不做前端集成
- 不启动 P3 个性化功能

## Decisions

### 1. 分阶段验证，逐模块合入

**选择**: 按 测试 → 迁移 → 合入 → 运行时 验证的顺序逐步推进

**备选方案**: 一次性提交所有文件并整体验证

**理由**: 分阶段可以精确定位问题。如果测试失败，可以立即定位到具体模块，避免一次性合入后难以回滚。

### 2. 全量测试而非抽样

**选择**: 运行 `pytest -v` 全量测试，不仅限于 P2 测试

**备选方案**: 只运行 P2 相关测试文件

**理由**: P2 模块与 P1 代码有集成点（ScoringService、FeedbackAggregator、PipelineAdapter），全量测试能捕获跨模块回归。

### 3. Migration 验证使用测试数据库

**选择**: 在测试环境执行 `alembic upgrade head`，不直接操作生产数据库

**理由**: Migration 包含 create_table 和 add_column 操作，必须验证无 SQL 语法错误和约束冲突。

## Risks / Trade-offs

- **[Migration 冲突]** → Migration 012（collection unique constraint fix）和 013 有先后依赖，需确认 head 指向正确
- **[测试环境数据库]** → 需要确认测试数据库连接配置存在且可访问
- **[端点验证依赖]** → 运行时验证需要数据库连接，若无可用 DB 则降级为静态路由检查
