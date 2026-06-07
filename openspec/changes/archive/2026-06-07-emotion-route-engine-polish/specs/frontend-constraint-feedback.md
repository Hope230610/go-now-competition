# Spec: Frontend Constraint UI & Feedback Trigger

## 背景

前端 `RouteResult` 页面硬编码 `time_budget_minutes: 240`，不传递其他约束参数。`submitRouteFeedback()` 已定义但从未被 UI 调用。用户无法自定义出行偏好，也无法对路线提供反馈。

## 需求

### 约束配置面板

在 RouteResult 页面的路线列表上方，添加可折叠的约束配置面板：

**约束项及选项**：

| 约束项 | UI 控件 | 选项 | 对应字段 |
|--------|---------|------|---------|
| 时间预算 | 分段按钮 | 1h / 2h / 3h / 4h | `time_budget_minutes` |
| 步行距离 | 分段按钮 | 500m / 1km / 2km | `max_walking_distance_meters` |
| 排队容忍 | 分段按钮 | 不排 / 短排 / 都行 | `queue_tolerance` |
| 美食偏好 | 分段按钮 | 无所谓 / 好吃的 / 精致的 | `food_preference` |
| 节奏 | 分段按钮 | 慢悠悠 / 正常 / 紧凑 | `pace` |

**交互**：
- 默认折叠，显示当前约束摘要（如 "3h · 1km · 不想排队"）
- 点击展开编辑
- 修改后点击 "重新生成路线" 调用 `POST /routes/plan`（带新约束）
- 生成中显示 loading 状态

### 路线反馈按钮

在每条 `RouteCard` 的底部操作栏中，添加显式反馈按钮：

```
┌────────────────────────────────────────┐
│  恢复路线  恢复优先  92%               │
│  ─────────────────────────────         │
│  ... (路线详情) ...                    │
│  ─────────────────────────────         │
│  [👍 适合我]  [👎 不合适]  [出发 →]    │
└────────────────────────────────────────┘
```

**反馈按钮行为**：
- 👍 适合我 → `POST /routes/{route_id}/feedback` with `action: "liked"`
- 👎 不合适 → `POST /routes/{route_id}/feedback` with `action: "disliked"`
- 点击后按钮变为已选状态（filled），不可重复点击
- 反馈成功后 toast 提示 "感谢反馈，下次推荐会更准确"

### TypeScript 接口更新

`RoutePlanResponse` 新增字段：
```typescript
interface EliminatedPOI {
  place_id: string;
  place_name: string;
  reason: string;
  reason_category: string;
}

interface RoutePlanResponse {
  // ... 现有字段
  eliminated_pois: EliminatedPOI[];
  cold_start?: boolean;
}
```

### 淘汰 POI 展示（可选）

在路线列表下方，以折叠区域展示 "也考虑过但没选的地点"：
- 默认折叠
- 每个被淘汰 POI 显示名称 + 原因
- 灰色卡片样式，区别于推荐路线

## 验收标准

- [ ] 约束面板可展开/折叠，选项可切换
- [ ] 修改约束后点击 "重新生成" 正确调用 API
- [ ] 路线卡片有 👍/👎 反馈按钮
- [ ] 反馈按钮调用 submitRouteFeedback() 并有视觉反馈
- [ ] 淘汰 POI 信息在 UI 中可查看（折叠区域）
- [ ] 冷启动标记时显示引导文案
