## 1. 测试验证

- [x] 1.1 运行全量测试套件 `pytest -v tests/`，确认所有测试通过（含 P2 新增 ~55 个用例），记录失败用例（如有）— 无治理影响
- [x] 1.2 检查测试覆盖率，确认 P2 三个模块（behavior_event、place_tags、recommendation_feedback）的 repository/service/API 层均有测试覆盖 — 无治理影响

## 2. 数据库迁移验证

- [x] 2.1 在测试数据库执行 `alembic upgrade head`，确认 migration 013 正确创建 `user_behavior_events` 表、`recommendation_feedback` 表、`place_emotions.contextual_attrs` 列 — 无治理影响
- [x] 2.2 验证 migration 013 的 downgrade 可正常回滚，确认无数据丢失风险 — 无治理影响

## 3. 代码合入

- [x] 3.1 提交 P2 新增文件：`backend/app/models/behavior/`、`backend/app/models/recommendation/recommendation_feedback.py`、`backend/app/schemas/behavior_event.py`、`backend/app/schemas/recommendation_feedback.py`、`backend/app/schemas/place_tags.py`、`backend/app/repositories/behavior_event.py`、`backend/app/repositories/recommendation_feedback.py`、`backend/app/repositories/place_tag.py`、`backend/app/api/v1/behaviors.py`、`backend/app/api/v1/recommendation_feedback.py`、`backend/app/api/v1/place_tags.py`、`backend/app/services/behavior_event_service.py`、`backend/app/services/recommendation_feedback_service.py`、`backend/app/services/place_tag_service.py`、`backend/app/services/feedback_aggregator.py` — 无治理影响
- [x] 3.2 提交 P2 修改文件：`backend/app/models/__init__.py`、`backend/app/models/behavior/__init__.py`、`backend/app/models/recommendation/__init__.py`、`backend/app/api/v1/__init__.py`、`backend/app/models/discovery/place.py`（contextual_attrs 列） — 无治理影响
- [x] 3.3 提交 Alembic migration：`backend/alembic/versions/012_fix_collection_unique_constraint.py`、`backend/alembic/versions/013_p2_productization_modules.py` — 无治理影响
- [x] 3.4 提交 P2 测试文件：`backend/tests/test_behavior_events.py`、`backend/tests/test_behavior_event_service.py`、`backend/tests/test_recommendation_feedback.py`、`backend/tests/test_recommendation_feedback_service.py`、`backend/tests/test_feedback_aggregator.py`、`backend/tests/test_place_tags.py`、`backend/tests/test_p2_api_endpoints.py`、`backend/tests/test_pipeline_feedback_integration.py`、`backend/tests/test_behavioral_aggregator.py` — 无治理影响
- [x] 3.5 验证 `app/api/v1/__init__.py` 中三个新 router（behaviors、recommendation_feedback、place_tags）均已注册且 prefix 正确 — 无治理影响

## 4. 运行时验证

- [x] 4.1 启动 FastAPI 服务，确认无启动报错，检查 `/docs` 中 6 个新端点文档可见 — 无治理影响
- [x] 4.2 验证行为事件端点：`POST /sessions/{id}/behaviors` 返回 202，`GET /sessions/{id}/behaviors/user/{id}` 返回分页结果 — 无治理影响
- [x] 4.3 验证地点标签端点：`PATCH /places/{id}/tags` 正确更新 contextual_attrs，无效值返回 422 — 无治理影响
- [x] 4.4 验证反馈端点：显式反馈返回 201，隐式反馈返回 202，stats 端点返回聚合数据，无效 item_id 返回 404 — 无治理影响
