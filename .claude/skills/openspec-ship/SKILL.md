---
name: openspec-ship
description: Full pipeline from explore direction to archived module. User provides a direction, Claude auto-chains through explore → propose → apply → verify → archive with zero extra interaction.
license: MIT
compatibility: Requires openspec CLI.
metadata:
  author: openspec
  version: "1.0"
---

# OpenSpec Ship — 一键交付流水线

用户提供一个方向描述，Claude 全自动完成：探索 → 提案 → 设计 → 规格 → 任务 → 实现 → 验证 → 归档。

**核心原则：explore 阶段之后，不问任何问题，不确认任何操作，全自动推进到底。**

---

## 触发方式

```
/opsx:ship 构建推荐反馈系统，支持用户对推荐结果点赞/踩
/opsx:ship 设计多城市支持方案（仅产出设计文档，不写代码）
```

从用户输入中提取：
- **方向描述**：要构建什么
- **深度信号**：
  - "设计"/"规划"/"出方案"/"只设计" → 深度 = `design-only`（到 tasks.md 为止）
  - "实现"/"开发"/"做出来"/无明确信号 → 深度 = `full`（全流程到 archive）

---

## 五阶段流水线

```
Phase 1        Phase 2       Phase 3         Phase 4       Phase 5
Explore  ──→  Propose  ──→   Apply    ──→    Verify  ──→  Archive
(交互式)       (自动)        (自动+并行)      (自动)        (自动)
```

**Phase 间不做任何确认，自动衔接。** 只有遇到无法自行解决的阻断性错误才暂停。

---

## Phase 1: Explore（交互式探索）

### 目标
理解用户方向、探索代码上下文、收敛到清晰的设计方案。

### 行为
- 以 `openspec-explore` skill 的姿态工作：好奇、可视化、基于代码现实
- 快速检查现有 specs、changes、相关代码
- 讨论方案、对比选择、画出关键架构
- **主动收敛**：不要无限讨论，一旦方案足够清晰就应该自动推进

### 退出条件（全部满足即自动进入 Phase 2）
1. 问题空间已明确
2. 方案已选定（不需要用户说"就这样"，Claude 自己判断方案已稳定）
3. 关键设计决策已做出

### 退出动作
```
## Direction Locked

**方案摘要**: [一段话总结]
**涉及能力**: capability-a, capability-b
**影响范围**: backend/app/services/..., backend/app/models/...

自动进入 Phase 2 → Propose
```

然后**立即继续，不等用户回应**。

### 深度为 design-only 时的处理
Phase 1 结束时声明 "Design-only mode. Stopping after tasks.md."，然后执行 Phase 2 后停止。

---

## Phase 2: Propose（自动提案生成）

### 行为
完全自动，不问用户。按 `openspec-propose` skill 的步骤执行：

1. 从方向描述派生 kebab-case 名称
2. `openspec new change "<name>"`
3. `openspec status --change "<name>" --json`
4. 按依赖顺序创建所有 artifacts：
   - **proposal.md** — 基于 Phase 1 的讨论总结 Why / What Changes / Capabilities / Impact
   - **specs/<capability>/spec.md** — 每个 capability 一个 delta spec
   - **design.md** — 记录技术决策、架构、取舍
   - **tasks.md** — checkbox 任务列表，每个任务 ≤2h
5. `openspec status --change "<name>"` 确认完成

### 重要规则
- proposal 的 Capabilities 列表直接影响后续 specs 数量和 apply 的并行度
- tasks.md 中标注每个任务的依赖关系和可并行标记
- 不做选择、不提问，所有模糊决策基于 Phase 1 的上下文做最合理推断

### 深度为 design-only 时
Phase 2 完成后输出：
```
## Design Complete

**Change**: <name>
**位置**: openspec/changes/<name>/
**产物**: proposal.md, design.md, specs/*.md, tasks.md

设计阶段完成，可随时运行 /opsx:apply <name> 开始实现。
```
然后 **STOP**。

---

## Phase 3: Apply（自动实现 + 并行 subagent）

### 核心策略：任务分组 + 并行 subagent

不是逐任务串行实现，而是：

```
读取 tasks.md
  │
  ▼
解析任务依赖图
  │
  ├── 无依赖任务 → 归入并行组
  ├── 仅依赖已完成组的任务 → 归入下一并行组
  └── 串行链 → 逐任务执行
  │
  ▼
每组内：拉起 N 个 subagent 并行工作
每完成一组：汇总结果，验证一致性
```

### Subagent 规范

每个 subagent：
- 类型：`claude`（有完整工具访问权）
- 隔离：在同一个 repo 内工作（不创建 worktree，因为任务共享同一代码树）
- 上下文：传入该任务对应的 spec 要求 + design 决策 + 相关文件路径
- 输出：改动文件列表 + 简要说明

### 并行组分配示例

```
tasks.md:
  - [ ] 1. DB migration: add feedback table         ← Group A（无依赖）
  - [ ] 2. Schema + Pydantic model                    ← Group A（无依赖）
  - [ ] 3. FeedbackRepository                          ← Group B（依赖 Group A）
  - [ ] 4. FeedbackService                             ← Group B（依赖 Group A）
  - [ ] 5. POST /api/v1/recommendation/feedback        ← Group C（依赖 Group B）
  - [ ] 6. Frontend: like/dislike buttons              ← Group C（依赖 Group B）
  - [ ] 7. Integration test                            ← Group D（依赖 Group C）

并行计划：
  Round 1 (并行): [Task 1] [Task 2]      ← 2 subagents
  Round 2 (并行): [Task 3] [Task 4]      ← 2 subagents
  Round 3 (并行): [Task 5] [Task 6]      ← 2 subagents
  Round 4 (串行): [Task 7]               ← 1 subagent
```

### Subagent Prompt 模板

```
## Context
Change: <change-name>
Spec: <relevant spec excerpts>
Design: <relevant design decisions>

## Your Task
<单个 task 的描述和要求>

## Files You May Need
- <相关文件路径>

## What To Do
1. 阅读相关文件
2. 实现该 task 对应的代码改动
3. 确保与现有代码风格一致
4. 完成后汇报：改动了哪些文件，为什么这样改

**只做这一个 task，不要越界。**
```

### 每轮结束后
1. 汇总所有 subagent 的改动
2. 快速检查跨 task 的一致性（import 冲突、接口不匹配、重复代码）
3. 标记该轮 tasks 为 `[x]`
4. Token 足够 → 继续下一轮
5. Token 紧张 → 总结当前进度，输出 `Continue` 提示

### 错误处理
- subagent 失败 → 读取其输出，理解原因，尝试修复后重试
- 接口不匹配 → 调整冲突方，继续
- 无法自动修复 → 暂停并报告具体问题

---

## Phase 4: Verify（自动验证）

### 行为
完全自动。按 `openspec-verify-change` skill 的逻辑：

1. 检查 tasks.md 所有 checkbox 已勾选
2. 对照 delta specs 检查所有 Requirement 有对应实现
3. 对照 design.md 检查关键决策被遵循
4. 输出三维度报告（Completeness / Correctness / Coherence）

### 验证结果处理
- **无 CRITICAL 问题** → 自动进入 Phase 5
- **有 CRITICAL 问题** → 自动修复（补充缺失实现），然后重新验证
- **修复 2 次仍无法通过** → 输出问题清单并暂停

---

## Phase 5: Archive（自动归档）

### 行为
完全自动。按 `openspec-archive-change` skill 的逻辑：

1. 确认所有 artifacts done
2. 对比 delta specs 与 main specs，自动 sync
3. `mv openspec/changes/<name> openspec/changes/archive/YYYY-MM-DD-<name>/`

### 输出
```
## Ship Complete ✓

**Change**: <name>
**归档位置**: openspec/changes/archive/YYYY-MM-DD-<name>/
**同步的 Specs**: capability-a, capability-b
**改动文件**: 共 N 个

从探索方向到归档完成，全流程结束。
```

---

## Token 管理

流水线可能很长，需要在关键节点输出紧凑的进度摘要：

```
## Progress: <change-name>

| Phase     | Status     |
|-----------|------------|
| Explore   | ✓ 完成     |
| Propose   | ✓ 完成     |
| Apply     | ◐ 3/7 tasks (Round 2) |
| Verify    | ○ 待执行   |
| Archive   | ○ 待执行   |

Next: 继续 Round 2 并行实现 Task 3 + Task 4
```

当上下文窗口压力大时（估计 >60% 占用）：
- 总结已完成工作（紧凑 bullet）
- 输出 `## Continue` 块，包含当前状态和下一步指令
- 让下一次对话可以从断点继续

---

## 不可自动化的场景（暂停条件）

| 场景 | 处理 |
|------|------|
| 探索阶段用户方向模糊，Claude 无法自行收敛 | 正常，继续探索直到清晰 |
| 需要外部系统信息（如第三方 API key、数据库连接串） | 暂停并说明需要什么 |
| 实现中遇到与 spec 冲突的设计问题 | 自动调整 spec 并继续 |
| subagent 全部失败且无法诊断原因 | 暂停并报告 |
| 磁盘空间不足、权限问题等环境错误 | 暂停并报告 |

**除此之外的任何情况，不暂停、不提问、不确认。**