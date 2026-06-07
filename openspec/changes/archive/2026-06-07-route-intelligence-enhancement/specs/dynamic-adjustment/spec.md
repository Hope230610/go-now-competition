## Capability: dynamic-adjustment

前端 RouteCard 接入已有后端动态调整 API。

### Behavior

**RouteCard 新增调整按钮**：

在 RouteCard 组件底部（展开状态下）新增按钮行：

```tsx
<div className="flex gap-2 mt-4">
  {ADJUSTMENTS.map(adj => (
    <button
      key={adj.type}
      onClick={() => onAdjust(route.route_id, adj.type)}
      disabled={isAdjusting}
      className="px-3 py-1.5 rounded-full text-sm bg-white/10 ..."
    >
      {adj.icon} {adj.label}
    </button>
  ))}
</div>
```

**调整按钮定义**：

```tsx
const ADJUSTMENTS = [
  { type: "less_walking", label: "少走路", icon: "🚶" },
  { type: "less_queuing", label: "少排队", icon: "⏳" },
  { type: "food_priority", label: "美食优先", icon: "🍜" },
  { type: "relaxation_priority", label: "放松优先", icon: "🍃" },
];
```

**调整流程**：

1. 用户点击按钮 → 设置 `isAdjusting=true`，按钮 disabled
2. 调用 `adjustRoute(routeId, adjustmentType)` — 已有 API 函数
3. 成功 → 替换当前路线数据，重新渲染
4. 失败 → 显示错误提示，恢复按钮可用状态
5. 完成 → `isAdjusting=false`

**Loading State**：

调整期间按钮显示 spinner 或文字变为"调整中..."。

### Invariants

- 调整按钮只在路线展开状态下显示
- 调整期间所有按钮 disabled
- 调整成功后路线数据完全替换（不是合并）
- 调整失败不丢失原路线

### Test Scenarios

1. **点击"少走路"**：路线重新生成，步行距离减少
2. **连续点击**：第一次未完成时第二次被 disabled
3. **API 失败**：显示错误提示，原路线不变
4. **调整后展开**：路线卡片保持展开状态
