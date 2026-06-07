## Why

Go Now 已完成 P1（情绪分类、推荐引擎、Prompt 管理、结构化输出）和 P2（用户行为记录、地点情绪标签、推荐反馈系统、行为聚合与管道集成）全部核心模块。项目进入产品验证阶段，但目前缺少贯穿完整业务链路的端到端测试——现有测试多为单元/集成测试，无法验证从用户输入到反馈回收的完整闭环。在面向真实用户发布前，必须建立 E2E 测试用例体系，覆盖正常流程、边界场景与异常恢复路径。

## What Changes

- 新增 E2E 测试用例文档，覆盖完整业务流程：用户输入 → 情绪识别 → 场景推理 → 推荐生成 → 行为推动语 → 用户反馈 → 管道聚合
- 覆盖异常与边界场景：空输入、地点无标签/标签冲突、AI 推荐为空/重复、网络/DB 异常、用户中途取消、危机输入拦截
- 用例格式：Markdown 表格，含用例名称、触发条件、预期结果、数据依赖、备注，便于直接转化为 pytest + httpx 自动化脚本
- 额外覆盖并发场景：多 session 并行、反馈与新分析并发提交

## Capabilities

### New Capabilities

- `e2e-test-suite`: 端到端测试用例设计，覆盖完整业务闭环（正常流 + 边界 + 异常 + 并发），输出为结构化 Markdown 表格，直接对齐 pytest 自动化

### Modified Capabilities

（无需修改现有 spec 的行为要求）

## Impact

- **新增文件**: `openspec/changes/e2e-test-cases/` 下 proposal/design/tasks 文档
- **测试基础设施**: 需确保 `tests/conftest.py` 中已有 async FastAPI test client（httpx AsyncClient）和测试数据库 fixtures
- **外部依赖**: 无新依赖；AI 调用在测试中需 mock（GeminiClient）
- **CI/CD**: E2E 用例后续应纳入 CI 流程，本次先完成用例设计
