## Capability: llm-route-planning

LLM 驱动的路线规划器，基于意图 + 候选 POI + 偏好历史生成有推理的候选路线。

### Behavior

**输入**：
- `ParsedIntent`（来自 Intent Parser）
- `CandidatePOIs`（来自 CandidateRetriever，按 stop_type 分组）
- `RecoverySequence`（来自 RecoveryProfile，如 ["release", "soothe", "pleasure"]）
- `PreferenceProfile`（来自 PreferenceExtractionService，可选）

**输出**：`list[RouteCandidate]`，每条包含：

```python
class RouteCandidate(BaseModel):
    stop_sequence: list[RouteStopCandidate]  # 2-4 个 stops
    reasoning: str                            # LLM 解释"为什么这样排"
    strategy: str                             # "recovery_focused" / "preference_aligned" / "exploratory"

class RouteStopCandidate(BaseModel):
    place_id: int
    place_name: str
    stop_type: str
    scene_id: str
    reasoning: str                            # 每个 stop 的选择理由
    estimated_dwell_minutes: int
```

**LLM 调用**：
- Prompt：`backend/app/prompts/route_planning.txt`
- 使用 `GeminiClient.generate_raw()` + `_extract_json()`
- Temperature: 0.5（适度创造性，但不过度随机）
- Prompt 中注入：
  - 恢复曲线约束（STRESS→RELEASE→CALM→RETURN 作为硬约束）
  - 候选 POI 列表（含 place_name、place_type、scene_id、distance）
  - 用户偏好摘要（top 3 place_type by visit count）
  - 情绪标签体系参考（8 维标签的语义说明）

**降级策略**：
- LLM 失败 → 调用现有 `RouteBuilder.build_routes()`（贪心 3 策略）
- LLM 输出的 place_id 不在候选列表中 → 过滤该 stop，如果剩余 < 2 个 stop 则降级
- LLM 输出的路线不满足时间/距离约束 → 后处理裁剪或降级

**硬约束（Prompt 中必须遵守）**：
1. 路线必须遵守恢复曲线：第 1 个 stop 的 stop_type 必须匹配 recovery_sequence[0]
2. 每条路线 2-4 个 POI
3. 3 条路线必须有策略差异（recovery_focused / preference_aligned / exploratory）
4. 不推荐用户 avoid 列表中的元素
5. 如果 food_required=true，路线中必须包含至少 1 个食物相关 stop

### Invariants

- 每条 RouteCandidate.stop_sequence 长度 ∈ [2, 4]
- 输出的 place_id 必须属于输入的 CandidatePOIs（不允许幻觉 POI）
- RouteCandidate.reasoning 非空且 > 10 字符
- 3 条 RouteCandidate 的 strategy 必须互不相同
- RouteCandidate 的 estimated_total_minutes ≤ ParsedIntent.duration_minutes

### Test Scenarios

1. **基本输出**：输入 stress + 10 个候选 POI → 输出 3 条路线，每条 2-4 个 stop
2. **恢复曲线遵守**：stress 状态 → 第 1 个 stop 必须是 release 类型（非 explore）
3. **偏好注入**：history 显示咖啡馆高频 → 路线中包含咖啡馆类 stop
4. **食物要求**：food_required=true → 至少 1 个 stop 是食物相关
5. **降级**：LLM 超时 → 返回 RouteBuilder 的贪心路线，日志标记 fallback
6. **无效 POI 过滤**：LLM 幻觉一个不存在的 place_id → 过滤该 stop
