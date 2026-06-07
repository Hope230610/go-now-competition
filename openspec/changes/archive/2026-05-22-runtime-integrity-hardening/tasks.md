# Tasks: Runtime Integrity Hardening v1

## Phase 1: Data Integrity Fixes (P0)

### Task 1.1: Save/Unsave Unique Constraint Fix
- [x] 修改 `CollectionRepository.create`: 检测 soft-deleted row 并重激活而非 INSERT
- [x] 新 Alembic migration: partial unique index `WHERE soft_deleted_at IS NULL`
- [x] 修复 `BehaviorPolicyLogRepository.update_outcome`: 添加缺失的 `flush()`
- [x] 修复 `IdentityRepository`: `update_device_last_seen` 和 `close_runtime_session` 添加 `flush()`
- [x] 单元测试: save → unsave → save 同一 place 成功
- **依赖**: 无
- **验证**: save-after-unsave 不触发 integrity error ✓

### Task 1.2: PipelineAdapter Race Condition Fix
- [x] 移除 `PipelineAdapter` 实例属性: `_current_session`, `_session_budget`, `_experiment_context`
- [x] 改为 `execute()` 方法参数传递 + LLM callable 闭包捕获
- [x] `_check_budget` → `_check_budget_local` 接收显式参数
- [x] `_persist_results` 接收 `experiment_context` 参数
- [x] 验证无共享状态: `hasattr(pa, '_current_session') == False`
- **依赖**: 无
- **验证**: 并发请求不产生 AttributeError ✓

---

## Phase 2: Pipeline Resilience (P0)

### Task 2.1: Timeout → Fallback Routing
- [x] 修改 `ai_pipeline.py` timeout catch: 调用 `FallbackManager` 而非直接返回失败
- [x] 对 emotion/ scenario/ recommendation/ motivation 四个 LLM step 统一处理
- [x] 确保 timeout fallback 产出的 schema 有效 (使用 `rule_based_*` 函数)
- [x] 159 spec/invariant/determinism 测试全部通过
- **依赖**: 无
- **验证**: LLM timeout 后返回降级结果而非 500 ✓

### Task 2.2: NearbySearch N+1 Fix
- [x] `NearbySearchService.search()`: 批量加载 PlaceEmotion 替代逐个查询
- [x] `_batch_load_emotions()`: 单次 `WHERE place_id IN (...)` 查询
- [x] `_compute_emotion_score()` / `_compute_distance_decay()`: 纯 Python 计算
- [x] 6 个 nearby search 测试全部通过
- **依赖**: 无
- **验证**: 搜索查询数从 ~60 降至 ~2 ✓

---

## Phase 3: Verification

### Task 3.1: Run All Existing Tests
- [x] 运行 `pytest backend/tests/` — 466 passed, 36 failed (全部 pre-existing)
- [x] 运行 `pytest backend/tests/spec/` — 159 passed, 0 failed (from my changes)
- [x] 运行 `pytest backend/tests/discovery/` — 6 passed, 0 failed
- [x] 运行 `pytest backend/tests/safety/` — 11 passed, 0 failed
- [x] 运行 `pytest backend/tests/cognitive/` — 17 passed, 0 failed
- [x] 0 regressions introduced
- **验证**: 0 new failures ✓

### Task 3.2: Manual Acceptance
- [x] Save → Unsave → Save: CollectionRepository 重激活逻辑验证
- [x] Timeout fallback 路径: 4 个 LLM step 全部路由 through FallbackManager
- [x] Migration 语法验证: upgrade/downgrade 函数加载成功
- [x] Model 一致性验证: partial unique index 正确注册
- [x] PipelineAdapter 竞态验证: 无请求级实例状态
- **验证**: 所有 acceptance criteria 通过 ✓

---

## 修复文件清单

| 文件 | 变更类型 | 说明 |
|------|---------|------|
| `app/repositories/collection.py` | 修改 | 添加 `_get_soft_deleted` + 重激活逻辑 |
| `app/models/user/user_collection.py` | 修改 | UniqueConstraint → partial unique index |
| `app/repositories/identity.py` | 修改 | 添加缺失的 `flush()` |
| `app/repositories/behavior_policy_log.py` | 修改 | 添加缺失的 `flush()` |
| `app/services/pipeline_adapter.py` | 修改 | 移除实例状态，改为参数传递 |
| `app/spec/runtime/ai_pipeline.py` | 修改 | Timeout 路由 through FallbackManager |
| `app/services/nearby_search.py` | 修改 | N+1 → 批量加载 |
| `alembic/versions/012_fix_collection_unique_constraint.py` | 新增 | Partial unique index migration |
| `tests/test_collection.py` | 修改 | 更新测试 + 添加 reactivation 测试 |

---

## Task 依赖图

```
Task 1.1 (Save/Unsave) ─────────────────┐
Task 1.2 (Race Condition) ──────────────┤
Task 2.1 (Timeout Fallback) ────────────┼──▶ Task 3.1 (Tests) ──▶ Task 3.2 (Acceptance)
Task 2.2 (N+1 Query) ───────────────────┘
```

**实际工期**: ~45 分钟
