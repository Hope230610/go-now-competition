# Spec: POI Seed Data Population

## 背景

当前 `seed_places.py` 有约 583 行数据（上海区域），但缺少配套的 UGC 特征向量和 Place Emotion Profiles。`POIUniverse.search_unified` 的 Layer 1（种子数据）查询 `place_scenes` 关联，需要足够的带关联 POI 才能生成有意义的路线。

## 需求

### 数据覆盖范围

目标城市：**上海**（演示城市）

需要覆盖的场景类型（对应 `SceneProfile` 的 12 种）：

| 场景类型 | 最少 POI 数 | 代表 POI |
|---------|-----------|---------|
| quiet_cafe | 5 | 独立咖啡馆、社区咖啡 |
| park_bench | 5 | 社区公园、城市绿地 |
| bookstore | 3 | 独立书店、图书馆 |
| river_walk | 3 | 滨江步道、河边小路 |
| viewpoint | 3 | 观景台、高层观景 |
| art_space | 3 | 画廊、艺术中心 |
| indie_shop | 3 | 创意市集、独立小店 |
| market | 4 | 菜市场、夜市 |
| nature_trail | 3 | 郊野公园、绿道 |
| spa | 2 | 按摩、温泉 |
| community_space | 3 | 社区活动中心 |
| open_square | 3 | 广场、步行街 |

**合计：≥40 个种子 POI**

### 每个 POI 需要填充的数据

1. **Place 表基础数据**（已有，扩展）
   - name, address, city, district, lat/lng, place_type, avg_stay_minutes
   - tags, atmosphere_summary, poi_category
   - rating, price_level (新增)

2. **place_emotions 关联**（已有，扩展）
   - emotion_label, scenario_type, weight, reason

3. **place_scenes 关联**（新增批量）
   - scene_id, affinity (0-1), source: "seed"

4. **ugc_features**（新增）
   - 7 维特征向量：quiet_score, crowd_score, wait_risk, solo_friendly, date_friendly, recovery_value, noise_level
   - source: "preset"

5. **place_emotion_profiles**（新增批量）
   - 8 维 emotion_scores + 5 维 recovery_scores
   - source: "rule_based", confidence: 0.8

### 数据生成方式

扩展现有种子脚本模式：
- `backend/app/db/seed_places.py` — 已有 Place + PlaceEmotion 种子
- 新增 `backend/app/db/seed_ugc_features.py` — UGC 特征种子
- 扩展 `backend/scripts/seed_emotion_profiles.py` — 确保所有种子 POI 有 emotion profiles
- 扩展 `backend/app/db/seed_place_scenes.py` — 确保种子 POI 与 scenes 关联

## 验收标准

- [ ] 上海区域 ≥40 个 POI 有完整 seed 数据
- [ ] 每个 seed POI 有 ugc_features 记录
- [ ] 每个 seed POI 有 place_emotion_profiles 记录
- [ ] 每个 seed POI 至少关联 1 个 scene
- [ ] POIUniverse.search_unified 对上海坐标返回 ≥10 个候选
