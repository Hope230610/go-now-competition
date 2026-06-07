## Why

Route Engine 存在 5 个已确认的运行期 Bug，其中 replanner.py 的元组解包错误会导致 `/routes/replan` 接口在任何真实调用场景下崩溃。QueueTolerance 在 5 个文件中各自维护独立映射，存在 key 拼写错误（`"medium"` vs `"moderate"`）和枚举值遗漏（`NONE`/`HIGH`），导致约束松弛行为不可预测。当前 70 个测试全部通过，但 replanner 模块零测试覆盖，`_evaluate_queue` 的 bug 未被任何测试路径触发。这些问题使得路线引擎在演示和比赛场景中不可信。

## What Changes

- 修复 `replanner.py:299` 的元组解包（2 变量接收 3 元组），改为正确解包并使用返回的 diversity_warning 和 eliminated_pois
- 统一 QueueTolerance 映射：`solver.py` 的 tolerance_map 修正 key（`"medium"` → `"moderate"`），补全 `NONE` 条目；`scoring_utils.py` 补全 `HIGH` 条目；`intent_parser.py` 和 `to_constraint_set()` 补全 `HIGH` 条目
- 修复全量测试中的所有失败用例（当前存在大量 F 和 E 标记）
- 为 replanner 模块补充测试覆盖（正常重规划、预算变化、时间变化、跳过 POI、站点替换）
- 前端 RouteResult.tsx 新增"重新规划"按钮，调用 `/routes/replan` 接口

## Capabilities

### New Capabilities

（无 — 本次为纯稳定化，不引入新能力）

### Modified Capabilities

- `route-replanning`: replanner.py 元组解包修复，确保 `/routes/replan` 端点可正常执行，不再因 ValueError 崩溃
- `route-optimizer`: optimize() 返回值在所有调用点统一解包为 3 元组（scored_routes, diversity_warning, eliminated_pois）
- `constraint-solver`: solver.py 的 `_evaluate_queue()` tolerance_map key 修正，queue_tolerance 所有 4 个枚举值（NONE/LOW/MODERATE/HIGH）在全部映射中一致
- `route-scoring`: scoring_utils.py 的 tol_map 补全 HIGH 条目
- `route-ui`: RouteResult.tsx 新增 replan 交互入口

## Impact

- **后端文件**: `replanner.py`, `optimizer.py`, `solver.py`, `scoring_utils.py`, `intent_parser.py`, `schemas/route.py`
- **前端文件**: `RouteResult.tsx`
- **测试文件**: 新增 `test_replanner.py`，修复现有测试失败
- **API**: `/routes/replan` 从崩溃变为可用
- **风险**: QueueTolerance 映射修改可能影响评分数值，需要回归测试验证
- **治理影响**: 无架构变更，无新边界，纯修复性质
