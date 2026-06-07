## Why

P2 三个后端模块（用户行为记录、地点情绪标签、推荐反馈系统）代码已全部完成，覆盖 model → schema → repository → service → API → test 全链路，但全部处于 untracked 状态，未合入主分支、未执行迁移验证。在进入 P3 个性化之前，必须先完成 P2 的落地验证，确保数据采集闭环可用。

## What Changes

- 运行全量测试套件（含 ~55 个 P2 新增测试），确认无回归
- 执行 Alembic migration 013 在测试数据库上的升级验证
- 将所有 P2 untracked 文件提交至主分支
- 启动服务进行 6 个新端点的运行时验证
- 确认 API 路由注册正确、数据库写入正常

> 不新增功能代码，仅验证并合入已实现的 P2 模块。

## Capabilities

### New Capabilities

（无新增，所有 P2 capability 已有对应 spec）

### Modified Capabilities

- `user-behavior-events`: 验证现有 spec 实现完整性，确认 API 行为符合 spec 定义
- `place-emotion-tags`: 验证 contextAttrs 更新端点与 recency-weighted voting 逻辑
- `recommendation-feedback`: 验证显式/隐式反馈端点、去重逻辑、FeedbackAggregator 聚合

## Impact

- **代码**: `backend/app/api/v1/`、`backend/app/services/`、`backend/app/repositories/`、`backend/app/models/`、`backend/app/schemas/` 下的 P2 新文件
- **数据库**: migration 013 新增 `user_behavior_events` 表、`recommendation_feedback` 表、`place_emotions.contextual_attrs` 列
- **API**: 6 个新端点（行为上报/查询、地点标签更新、显式反馈、隐式反馈、反馈统计）
- **依赖**: 无新增外部依赖
