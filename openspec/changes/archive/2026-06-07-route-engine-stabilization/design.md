## Context

Route Engine 当前有 5 个已确认的运行期 Bug，分布在 replanner、solver、scoring、intent_parser 四个模块中。核心问题是：

1. **replanner.py:299 元组解包错误** — `scored_routes, _ = self._optimizer.optimize(...)` 接收 2 变量但 optimize() 返回 3 元组，运行时必崩 ValueError。所有其他调用点（recovery_route_generator.py、测试文件）均已正确解包为 3 变量。replanner 模块零测试覆盖。

2. **QueueTolerance 映射碎片化** — 枚举定义在 `schemas/route.py`（NONE/LOW/MODERATE/HIGH），但 5 个使用点各自维护独立映射：
   - `solver.py:236` — key 写错（`"medium"` 而非 `"moderate"`），缺 `"none"`
   - `scoring_utils.py:73` — 缺 `"high"`
   - `intent_parser.py:86` — 缺 `"high"`
   - `to_constraint_set()` — 缺 `"high"`

3. **全量测试存在失败** — pytest 跑出大量 F 和 E 标记，具体失败用例待分类。

技术栈：FastAPI · Python 3.12 · Pydantic。架构已冻结（Phase Policy 2026-05-19）。

## Goals / Non-Goals

**Goals:**
- replanner.py 不再因 ValueError 崩溃，`/routes/replan` 端点可正常调用
- QueueTolerance 所有 4 个枚举值在全部映射中一致，消除 `"medium"`/`"moderate"` 混淆
- 全量测试通过率 >= 95%
- replanner 模块有测试覆盖
- 前端 RouteResult 页面可触发 replan

**Non-Goals:**
- 不新增功能（不加 UGC、不加画像、不加评分器 V2）
- 不修改 optimize() 返回值签名（3 元组是正确的）
- 不重构 QueueTolerance 枚举定义本身
- 不修改架构

## Decisions

### D1: replanner.py 修复策略 — 直接修正解包，不做接口抽象

**选择**: 将 `scored_routes, _ = ...` 改为 `scored_routes, _, _ = ...`

**替代方案**: 提取 `optimize()` 返回值为 NamedTuple/Pydantic model。放弃原因：属于重构，超出稳定化范围，且其他调用点已正确解包。

**理由**: 最小改动，只修 broken 的那一行。optimize() 的 3 元组签名已稳定（recovery_route_generator.py 和所有测试都用 3 变量解包）。

### D2: QueueTolerance 统一策略 — 用枚举成员作 map key，不新建 constants 文件

**选择**: 将所有 tolerance_map/tol_map/queue_map 的 key 从裸字符串改为 `QueueTolerance.XXX.value`，同时补全缺失条目。

**替代方案**: 新建 `domain/route_constants.py` 定义字符串常量。放弃原因：已有枚举定义，再加常量层是多余抽象。

**具体修改**:
- `solver.py:236` — `tolerance_map` key 从 `"medium"` 改为 `"moderate"`，新增 `"none": 0.1`
- `scoring_utils.py:73` — `tol_map` 新增 `"high": 0.9`
- `intent_parser.py:86` — `queue_map` 新增 `"high": "high"`
- `to_constraint_set():261` — `queue_map` 新增 `"high": QueueTolerance.HIGH`

### D3: 测试修复策略 — 先分类再修

**选择**: 先跑全量测试收集所有失败，按 Critical/High/Medium/Low 分类，按优先级逐个修复。

**理由**: 当前不清楚失败根因，可能是 Bug 也可能是环境/依赖问题。分类后再决定修复策略。

### D4: 前端 Replan 入口 — 在 RouteResult.tsx 新增按钮

**选择**: 在路线结果页新增"重新规划"按钮，点击后调用 `/routes/replan` 接口，传入 `original_route_id`、已完成站点、更新后的约束。

**替代方案**: 在地图组件上加交互式拖拽重规划。放弃原因：复杂度太高，超出稳定化范围。

## Risks / Trade-offs

- **[Risk] QueueTolerance 映射修改影响评分数值** → 修复 key 后 `_evaluate_queue` 对 MODERATE 和 NONE 的评分行为会变化（之前碰巧 default 0.6 其中 MODERATE 对了但 NONE 错了）。Mitigation：修改后跑全量测试回归，重点验证包含 queue_tolerance 的测试用例。

- **[Risk] 全量测试失败根因不明** → 可能涉及环境配置、数据库连接、mock 不一致等问题。Mitigation：先分类，如果是环境问题则标记 skip 并记录，不阻塞代码修复。

- **[Risk] replan 前端调用可能触发其他未发现的 Bug** → replanner 模块零测试覆盖，可能有除解包外的其他问题。Mitigation：先补 replanner 单测，验证核心路径后再接前端。

## Migration Plan

无数据库迁移。无 API 签名变更。纯代码修复，可直接部署。
