## Capability: poi-emotion-tagger

LLM 批量生成 POI 情绪标签，替代手工 YAML 规则。

### Behavior

**POIEmotionTagger**：

新增 `backend/app/services/poi_emotion_tagger.py`。

输入：
- `place_type: str` — POI 类别（如 "咖啡厅"、"公园"）
- `tags: list[str]` — POI 标签
- `rating: float | None` — 评分
- `price_level: str | None` — 价格档位
- `atmosphere_summary: str | None` — 氛围描述

输出（写入 `Place.need_scores`）：

```json
{
  "quiet": 0.9,
  "social": 0.2,
  "recovery": 0.8,
  "exploration": 0.3,
  "creative": 0.4,
  "nature": 0.1,
  "foodie": 0.3,
  "romantic": 0.1
}
```

**LLM Prompt**：

```
你是地点情感分析专家。根据以下 POI 信息，生成 8 维情绪标签（0.0-1.0）。
不要输出解释，只输出 JSON。

POI 类别：{{place_type}}
标签：{{tags}}
评分：{{rating}}
价格：{{price_level}}
氛围：{{atmosphere_summary}}
```

**批量生成工具**：

`backend/scripts/generate_poi_emotion_tags.py`

```python
# 扫描所有 need_scores 为空的 Place
# 调用 POIEmotionTagger 生成标签
# 回写 Place.need_scores
# 支持 --dry-run 预览
# 支持 --limit N 限制数量
```

**CandidateRetriever 集成**：

在 `retrieve_candidates()` 的排序逻辑中，优先使用 `need_scores` 参与排序：

```python
# 当前排序：match_score
# 改后排序：match_score * (1 + need_score_alignment) / 2

need_scores = place.need_scores or {}
recovery_alignment = need_scores.get(stop_type_emotion, 0.5)
adjusted_score = match_score * 0.7 + recovery_alignment * 0.3
```

### Invariants

- `need_scores` 每个维度范围 [0.0, 1.0]
- 批量工具支持 `--dry-run` 和 `--limit`
- 已有 `need_scores` 的 Place 不重复生成（除非 `--force`）
- LLM 失败的 POI 保留 `need_scores=None`，不影响其他 POI

### Test Scenarios

1. **咖啡厅生成**：place_type="咖啡厅" → quiet≥0.7, foodie≥0.3
2. **公园生成**：place_type="公园" → nature≥0.8, recovery≥0.7
3. **批量执行**：100 个 POI → 全部 need_scores 填充
4. **重复跳过**：已有 need_scores 的 POI → 跳过
5. **dry-run**：`--dry-run` → 打印但不写入
6. **LLM 失败**：单个 POI 失败 → 跳过，不影响后续
