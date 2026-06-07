# Proposal: Runtime Integrity Hardening v1

> 将系统从「功能完备」推进到「生产可靠」

---

## 1. 问题陈述

系统已实现 14-step AI pipeline + behavior control layer + experiment system，但存在 4 个 P0 数据完整性/稳定性问题，阻止生产部署：

1. **Save/Unsave 唯一约束冲突** — soft-delete 后重新 save 会触发 DB integrity error
2. **PipelineAdapter 竞态条件** — 单例 adapter 的实例属性在并发请求下竞态
3. **Timeout 绕过 Fallback** — 超时直接返回失败，不走 fallback chain，导致可避免的 pipeline 失败
4. **NearbySearch N+1 查询** — 每次搜索 60-180 次 DB 查询，无法承受生产负载

---

## 2. 治理影响

| 影响范围 | 评估 |
|---------|------|
| Migration | 需新增 1 个 partial unique index（不影响现有数据） |
| API 契约 | 无变更 — 所有修复对客户端透明 |
| Pipeline 行为 | Timeout 路径变更：从「失败」降级为「fallback」 |
| Schema | 无变更 |
| 安全层 | 无影响 |
| 实验系统 | 无影响 |

---

## 3. 修复范围

### Fix 1: Save/Unsave Constraint
- `CollectionRepository.create` 增加 soft-deleted row 重激活逻辑
- 新 migration: partial unique index `WHERE soft_deleted_at IS NULL`
- 修复 `BehaviorPolicyLogRepository` 和 `IdentityRepository` 缺失的 `flush()`

### Fix 2: PipelineAdapter Race Condition
- 将 `self._current_session` / `self._session_budget` / `self._experiment_context` 改为 per-request 参数传递
- 不新增类，不改架构

### Fix 3: Timeout → Fallback Routing
- Timeout catch 中调用 `FallbackManager` 而非直接返回失败
- 确保 emotion/ scenario/ recommendation/ motivation 四个 LLM step 在 timeout 时仍有 fallback 产出

### Fix 4: NearbySearch N+1
- 批量加载 `PlaceEmotion` 替代逐个查询
- `search_tiered()` 合并三次搜索结果去重

---

## 4. 回滚策略

所有修复均为向后兼容：
- Fix 1: migration 可逆 (`DROP INDEX`)
- Fix 2: 参数传递变更无 DB 影响
- Fix 3: Fallback 路径仅在 timeout 时触发，正常路径不变
- Fix 4: 查询优化无行为变更

---

## 5. 成功标准

- Save → Unsave → Save 同一 place 不报错
- 并发 /analyze 请求不产生 AttributeError
- LLM timeout 后仍返回有效 fallback 结果而非 500
- NearbySearch 查询数从 ~60 降至 ~4
- 所有现有测试通过
