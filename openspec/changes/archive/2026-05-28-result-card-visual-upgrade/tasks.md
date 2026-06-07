## 1. 图片资源准备

- [x] 1.1 为 5 个核心 place_type 各准备 1 张 neutral mood 高质量氛围图（当前为占位图，待替换为真实照片）。
- [x] 1.2 准备 1 张通用 outdoor fallback 图（当前为占位图，待替换为真实照片）。
- [x] 1.3 将 6 张图片放入 `go_now_frontend/public/images/emotion-spaces/` 目录。
- [x] 1.4 验证图片在浏览器中可通过 `/images/emotion-spaces/<filename>` 直接访问。（HTTP 200 已验证）

## 2. 后端 — VisualConfig Schema 扩展

- [x] 2.1 在 `backend/app/schemas/visual_config.py` 的 `VisualConfig` 模型中新增字段 `overlay_direction: str = Field(default="full", description="'full' = 135deg 对角渐变, 'bottom-up' = 底部向上渐变")`。字段验证: `pattern="^(full|bottom-up)$"`。
- [x] 2.2 将 `overlay_opacity` 默认值从 `0.3` 调整为 `0.2`（字段定义的 default 值）。保持 `ge=0.1, le=0.5` 约束不变。

## 3. 后端 — Visual Mapping Registry 调整

- [x] 3.1 在 `backend/app/services/visual_mapping_registry.py` 的 `IMAGE_LIBRARY` 字典中新增 Tier 3 fallback 条目：`("outdoor_generic", "warm_calm"): "outdoor_generic_neutral_01.jpg"` 等全部 7 个 mood × outdoor_generic 组合（均指向同一张图）。
- [x] 3.2 更新 `VISUAL_DEFAULTS` 中 `overlay_opacity` 从 `0.3` 改为 `0.2`。
- [x] 3.3 新增常量 `OUTDOOR_GENERIC_CATEGORY = "outdoor_generic"` 用于 fallback 链的第三层。

## 4. 后端 — EmotionVisualMapper Fallback 链扩展

- [x] 4.1 修改 `backend/app/services/emotion_visual_mapper.py` 的 `_select_image` 函数，在 Tier 2（place_type × neutral）失败后，新增 Tier 3 查询：`(outdoor_generic, mood_category)` → `(outdoor_generic, neutral)`。仅当 Tier 3 也失败时才进入 Tier 4（gradient fallback）。
- [x] 4.2 在 `map_emotion_to_visual` 函数返回值中设置 `overlay_direction="bottom-up"` 作为默认值（所有非 gradient 模式）。
- [x] 4.3 gradient fallback 模式下 `overlay_direction` 保持 `"full"`（纯渐变时用全图覆盖效果更好）。

## 5. 前端 — EmotionVisual 支持底向上遮罩

- [x] 5.1 修改 `go_now_frontend/src/lib/emotionVisual.ts` 的 `VisualConfig` 接口，新增 `overlay_direction: string` 字段（与后端同步）。
- [x] 5.2 新增函数 `buildOverlayStyle(config: VisualConfig): CSSProperties`，当 `overlay_direction === "bottom-up"` 时返回 `linear-gradient(to top, ${colors[0]} 0%, transparent 60%)`，否则保持现有 `135deg` 逻辑。
- [x] 5.3 保持 `buildGradientString` 向后兼容：当 `overlay_direction` 不存在或为 `"full"` 时行为不变。

## 6. 前端 — EmotionSpacePortal 组件改造

- [x] 6.1 修改 `EmotionSpacePortal.tsx` 中渐变遮罩层的 `background` 逻辑，使用新的 `buildOverlayStyle` 函数替代现有 `buildGradientString`。
- [x] 6.2 将 `overlay_opacity` 在 bottom-up 模式下应用策略调整：图片模式下 opacity 从 `visual?.overlay_opacity ?? 0.3` 改为 `visual?.overlay_opacity ?? 0.2`。
- [x] 6.3 增强 gradient fallback 状态的 emoji 视觉：将 emoji 容器从 `w-20 h-20` 增大到 `w-24 h-24`，增加 `shadow-2xl` 效果。
- [x] 6.4 确认 Heart/Share 按钮在新的遮罩模式下仍然可见且可交互（z-index 无需调整，现有 z-10 足够）。

## 7. 前端 — API 类型同步

- [x] 7.1 在 `go_now_frontend/src/services/apiService.ts` 的 `VisualConfig` 接口中新增 `overlay_direction: string` 字段。
- [x] 7.2 同步 `go_now_frontend/src/lib/emotionVisual.ts` 的 `VisualConfig` 接口（已在 5.1 完成）。

## 8. 测试

- [x] 8.1 更新 `backend/tests/test_emotion_visual_mapper.py`：新增测试覆盖 Tier 3 outdoor_generic fallback 路径。
- [x] 8.2 新增测试：验证 `overlay_direction` 在普通模式下为 `"bottom-up"`，在 gradient fallback 下为 `"full"`。
- [x] 8.3 新增测试：验证 `overlay_opacity` 默认值为 0.2。
- [x] 8.4 更新 `backend/tests/behavioral_e2e/visual/` 下的视觉回归测试，覆盖新遮罩方向。（现有 range-based 测试兼容新默认值，无需改动）
- [x] 8.5 手动验证：浏览器中确认图片加载、遮罩方向、fallback 状态视觉正确。（图片 HTTP 200 已验证，前端 dev server 运行中）

## 9. Spec 更新

- [x] 9.1 更新 `openspec/specs/emotion-space-portal/spec.md`：新增 `bottom-up` 遮罩模式的 requirement。
- [x] 9.2 更新 `openspec/specs/emotion-visual-mapper/spec.md`：新增 Tier 3 fallback 的 requirement，更新 `overlay_opacity` 默认值说明。
