## Context

Go Now 已完成 aggressive-lifestyle-v2 的功能实现（38/52 tasks），Verification Report 识别出 7 个 Critical 和 6 个 Warning。项目处于 Feature Complete 到 Beta 验证的过渡阶段。核心产品假设——"用户会形成 情绪→出发→到达→记录→再次使用 闭环"——尚未被真实数据验证。

## Goals / Non-Goals

**Goals:**
- 修复全部 P0 稳定性问题，确保系统在 Beta 阶段不会因已知 bug 影响用户体验
- 建立完整的行为埋点体系，能够回答"用户为什么没出门"这个核心问题
- 建立 Beta 漏斗仪表板，实时观测全链路转化率
- 验证行为学习管道是否真正从 ARRIVED/ABANDONED 信号中学习
- 冻结功能边界，防止 Beta 期间的功能蔓延

**Non-Goals:**
- 不新增任何产品功能或页面
- 不修改推荐算法策略
- 不扩展 Prompt 体系
- 不做 Schema Migration
- 不改动 API Contract

## Decisions

### D1: P0 Bug Fix 策略——纯增量修复

**选择**: 所有 5 个 P0 修复均为在现有代码路径中增加分支或字段，不重构现有逻辑
**理由**: Beta 阶段稳定性优先，最小化回归风险

### D2: 埋点复用现有 eventService 架构

**选择**: 前端新增事件函数统一放在 `eventService.ts`，调用现有 `POST /sessions/{id}/events` 端点
**替代方案**: 新建独立的 telemetry service 和端点
**理由**: 复用现有基础设施，无需新增 API 端点或数据库表，埋点数据已存储在 `InteractionLog` 表中

### D3: Beta Funnel 为独立只读端点

**选择**: 新增 `GET /api/v1/metrics/beta` 从 InteractionLog 实时聚合漏斗数据
**替代方案**: 独立的 analytics 数据库或定时任务
**理由**: Beta 阶段用户量小（100+），实时聚合足够，无需引入额外基础设施

### D4: 行为学习验证通过集成测试完成

**选择**: 编写集成测试模拟 10 次 ARRIVED + 10 次 ABANDONED，验证 BehaviorAggregator/PreferenceProfile/MotivationalContext 变化
**替代方案**: 手动验证
**理由**: 可重复、可自动化、可作为回归测试

### D5: Beta Freeze 通过 CLAUDE.md 策略执行

**选择**: 在 CLAUDE.md 中明确冻结边界，禁止新增页面/Tab/推荐策略/Prompt 体系
**理由**: 利用已有的 Claude Code 指令体系，无需额外工具

## Risks / Trade-offs

- **[Risk] 埋点数据量增长** → InteractionLog 表在 Beta 期间可能快速增长。Mitigation: Beta 阶段用户量小（100+），暂不担心；上线前需评估索引和归档策略
- **[Risk] P0 修复引入回归** → 修改 session.py/encouragement_service.py 可能影响现有流程。Mitigation: 所有修复为纯增量分支，不改动现有代码路径；集成测试覆盖
- **[Risk] 漏斗数据在冷启动阶段无意义** → 新用户只有少量事件，转化率统计不可靠。Mitigation: Dashboard 标注样本量，低于 10 的指标显示"数据不足"
- **[Trade-off] 实时聚合 vs 预计算** → 实时聚合在大数据量下性能差，但 Beta 阶段规模足够

## Migration Plan

1. **Phase 1 (Day 1-2)**: P0 Bug Fix — 纯增量修复，可独立部署
2. **Phase 2 (Day 3-5)**: Behavior Telemetry — 前端埋点 + 后端事件收集
3. **Phase 3 (Day 5-7)**: Beta Funnel Dashboard — API + 前端可视化（可选）
4. **Phase 4 (Day 7-8)**: Behavior Learning Verification — 集成测试
5. **Phase 5 (Day 8+)**: Beta Freeze — 更新 CLAUDE.md

每个 Phase 独立可部署，回滚策略为逐 Phase 回退。

## Open Questions

- Beta Funnel Dashboard 是否需要前端页面？还是仅 API + 手动查询？
- 埋点事件是否需要采样？（100 用户级别不需要，但需考虑未来扩展）
- Beta Freeze 持续多久？（建议至少 2 周收集 100+ 用户数据）
