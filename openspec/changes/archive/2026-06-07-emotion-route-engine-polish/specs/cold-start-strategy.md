# Spec: User Cold Start Strategy

## 背景

当前系统要求用户有历史偏好数据才能生成个性化路线。新用户（无历史行为）的 `user_preference_profiles` 记录为空，导致 `history_affinity` 维度得分固定为 0.5，路线个性化程度低。

## 需求

### Intent-Driven Default Profile

当用户无 `UserPreferenceProfile` 记录时，基于 `ParsedIntent` 动态构建临时画像：

```
ParsedIntent 字段 → UserPreferenceProfile 字段映射：

mood (情绪标签)        → scene_preferences[mood_scene] = 0.7
food_required          → scene_preferences["foodie"] = 0.6 (if true)
companions (同行者)     → scene_preferences["social" or "solo"] = 0.5
walking_preference     → constraint_tendencies["walk"] = mapped_value
queue_tolerance        → constraint_tendencies["queue"] = mapped_value
budget_level           → constraint_tendencies["budget"] = mapped_value
```

### 实现位置

在 `backend/app/api/v1/routes.py` 的 `POST /routes/plan` 端点中，现有逻辑：
```python
# 现有代码（约 line 65）
profile = await load_preference_profile(user_id)
```

扩展为：
```python
profile = await load_preference_profile(user_id)
if profile is None:
    profile = build_cold_start_profile(parsed_intent)
```

`build_cold_start_profile` 放在 `backend/app/services/preference_learning/service.py` 中。

### 冷启动标记

临时画像不写入数据库，但需要在 `RoutePlanResponse` 中标记：
```json
{
  "cold_start": true,
  "routes": [...]
}
```

前端可据此展示引导文案："根据你刚才的描述，为你推荐了这些路线。多走几条后，推荐会更准确。"

## 验收标准

- [ ] 无历史偏好的用户调用 POST /routes/plan 不报错
- [ ] 返回的路线基于意图有合理的个性化（非全部 0.5 默认值）
- [ ] 响应包含 `cold_start: true` 标记
- [ ] 有历史偏好的用户行为不变
