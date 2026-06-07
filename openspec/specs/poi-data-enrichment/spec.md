## Capability: poi-data-enrichment

从高德 API 获取 POI 评分/人均/标签数据，扩展 Place 模型，增加价格过滤。

### Behavior

**Amap Client 变更**：

`poi_client.py:127` 将 `"extensions": "base"` 改为 `"extensions": "all"`。响应中 `biz_ext` 将包含：
- `rating`：评分（字符串，如 "4.5"）
- `cost`：人均消费（字符串，如 "88"）
- `tag`：标签（字符串）

**Place Model 新增字段**：

```python
rating: Mapped[float | None] = mapped_column(Float, nullable=True, comment="POI rating 1.0-5.0")
price_level: Mapped[str | None] = mapped_column(String(5), nullable=True, comment="Price level: $/$$/$$$")
popularity_score: Mapped[float | None] = mapped_column(Float, nullable=True, comment="Popularity 0.0-1.0")
```

**Price Normalizer**：

```python
def normalize_price(cost_str: str | None) -> str | None:
    if not cost_str:
        return None
    cost = float(cost_str)
    if cost <= 50:
        return "$"
    elif cost <= 150:
        return "$$"
    else:
        return "$$$"
```

**CandidateRetriever 价格过滤**：

在 `retrieve_candidates()` 中，根据 `ConstraintSet` 的预算等级过滤：
- `budget_level=low`（从 ParsedIntent）：排除 `price_level="$$$"`
- `budget_level=medium`：不过滤
- `budget_level=high`：排除 `price_level="$"`

同时输出 `price_match_score`（0.0-1.0）供 Route Scorer 使用。

### Invariants

- `rating` 范围 [0.0, 5.0]
- `price_level` 只允许 `$`、`$$`、`$$$`、`None`
- `popularity_score` 范围 [0.0, 1.0]
- 价格过滤不能将候选池清空（至少保留 1 个 POI）

### Test Scenarios

1. **高德返回评分**：`extensions=all` 后 `biz_ext.rating="4.5"` → Place.rating = 4.5
2. **价格映射**：cost="88" → price_level="$$"
3. **低价过滤**：budget_level=low → 不包含 $$$ POI
4. **空值处理**：cost 为空 → price_level=None，不参与过滤
5. **候选池保护**：所有 POI 都是 $$$ 但 budget=low → 保留最低价的 1 个
