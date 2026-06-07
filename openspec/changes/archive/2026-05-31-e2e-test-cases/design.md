## Context

Go Now 已完成 P1（情绪分类、推荐引擎、Prompt 管理、结构化输出）和 P2（行为记录、地点情绪标签、推荐反馈、行为聚合）全部核心模块。现有测试覆盖了单元测试（纯函数如行为概率估算、策略引擎、干预校准）和部分集成测试（管道集成、反馈聚合、会话服务），但缺少从 HTTP 请求入口到数据库写入再到响应返回的完整 E2E 链路验证。

测试基础设施现状：
- `tests/conftest.py` 已有 async PostgreSQL fixtures 和 httpx AsyncClient
- GeminiClient 在测试中已通过 mock 替代
- 已有 `test_pipeline_integration.py` 覆盖管道集成（非 HTTP 层）
- 已有 `test_session_service.py` 覆盖会话服务（非 HTTP 层）

## Goals / Non-Goals

**Goals:**
- 设计覆盖完整业务流程的 E2E 测试用例：用户输入 → 情绪识别 → 场景推理 → 推荐生成 → 行为推动语 → 用户反馈 → 管道聚合
- 用例格式为结构化 Markdown 表格，含：用例名称、触发条件、预期结果、数据依赖、备注
- 覆盖边界场景：空输入、超长输入、地点无标签/标签冲突、AI 推荐为空/重复、并发 session、反馈与新分析并发
- 覆盖异常恢复：网络超时、DB 写入失败、用户中途取消（session 超时）、危机输入拦截与安全降级
- 用例设计直接对齐 pytest + httpx AsyncClient 自动化脚本

**Non-Goals:**
- 不编写实际 pytest 代码（本次只输出用例设计）
- 不修改现有业务代码或 spec
- 不覆盖前端 E2E（已有 `frontend-e2e` spec）
- 不做性能/压力测试用例（属于专项范畴）
- 不引入新的测试框架或依赖

## Decisions

### Decision 1: 用例表格而非代码作为产出物

**选择**: 输出 Markdown 表格格式的用例设计文档

**理由**: 
- 用例先于代码，便于团队评审和对齐预期
- Markdown 表格可直接复制转化为 pytest parametrize 数据
- 降低实现门槛，非开发人员也能评审测试覆盖度

**替代方案**: 直接写 pytest 代码 → 跳过评审环节，不利于用例完整性审查

### Decision 2: Mock AI 层而非集成真实 Gemini API

**选择**: E2E 测试中 mock GeminiClient 返回预设结构化数据

**理由**:
- E2E 测试验证的是管道编排和数据流转，不是 AI 模型质量
- 避免 API 调用成本和网络不确定性
- 测试结果可重复

**替代方案**: 集成真实 API → 成本高、不可重复、测试速度慢

### Decision 3: 用例按业务域分组而非按层级

**选择**: 按业务域分组（主流程、反馈闭环、行为控制、安全、边界异常、并发）

**理由**: 与产品功能对齐，便于产品经理和 QA 理解覆盖范围
- 每个业务域对应一个用例表格
- 便于按优先级分批实现自动化

### Decision 4: 数据依赖通过 fixture 工厂管理

**选择**: 每个用例明确标注数据依赖（session_id, place_id, device_id 等），实现时通过 pytest fixture 工厂创建

**理由**:
- E2E 测试需要预置数据（地点标签、历史反馈），fixture 工厂保证隔离性
- 数据依赖标注在用例表中，便于审查测试数据完整性

## Risks / Trade-offs

| 风险 | 缓解措施 |
|------|---------|
| Mock 过度导致 E2E 测试无法发现 AI 层真实问题 | E2E 专注管道编排；AI 质量由 spec 测试和集成测试覆盖 |
| 用例表格庞大，维护成本高 | 按业务域分组，每组独立维护；标注优先级（P0/P1/P2）便于取舍 |
| 并发场景难以稳定复现 | 使用 asyncio.gather + 固定 seed；并发用例标记为 flaky-tolerant |
| 测试数据库状态污染 | 每个 E2E 用例使用独立 transaction fixture，测试后回滚 |
