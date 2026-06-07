"""API v1 router."""

from fastapi import APIRouter

from app.api.v1.sessions import router as sessions_router
from app.api.v1.events import router as events_router
from app.api.v1.feedback import router as feedback_router
from app.api.v1.memory import router as memory_router
from app.api.v1.profile import router as profile_router
from app.api.v1.discovery import router as discovery_router
from app.api.v1.device import router as device_router
from app.api.v1.places import router as places_router
from app.api.v1.collections import router as collections_router
from app.api.v1.experiment import router as experiment_router
from app.api.v1.behaviors import router as behaviors_router
from app.api.v1.recommendation_feedback import router as rec_feedback_router
from app.api.v1.place_tags import router as place_tags_router
from app.api.v1.runtime import router as runtime_router
from app.api.v1.preferences import router as preferences_router
from app.api.v1.longitudinal import router as longitudinal_router
from app.api.v1.experiment_runtime import router as experiment_runtime_router
from app.api.v1.funnel import router as funnel_router
from app.api.v1.action import router as action_router
from app.api.v1.reentry import router as reentry_router
from app.api.v1.scenes import router as scenes_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.emotion_space_debug import router as esm_debug_router
from app.api.v1.metrics import router as metrics_router
from app.api.v1.routes import router as routes_router
from app.api.v1.action_routes import router as action_intelligence_router

router = APIRouter()
router.include_router(sessions_router, prefix="/sessions", tags=["sessions"])
router.include_router(events_router, prefix="/sessions/{session_id}/events", tags=["events"])
router.include_router(feedback_router, prefix="/sessions/{session_id}/feedback", tags=["feedback"])
router.include_router(collections_router, tags=["collections"])
router.include_router(memory_router, prefix="/user/memory", tags=["memory"])
router.include_router(profile_router, prefix="/user", tags=["user-profile"])
router.include_router(discovery_router, prefix="/discovery", tags=["discovery"])
router.include_router(device_router, prefix="/device", tags=["device"])
router.include_router(places_router, prefix="/places", tags=["places"])
router.include_router(experiment_router, prefix="/experiment", tags=["experiment"])
# P2: Behavior events
router.include_router(behaviors_router, prefix="/sessions/{session_id}/behaviors", tags=["behaviors"])
# P2: Recommendation feedback (per-item)
router.include_router(rec_feedback_router, tags=["recommendation-feedback"])
# P2: Place contextual tags
router.include_router(place_tags_router, prefix="/places", tags=["place-tags"])
# P3.1: Runtime observability
router.include_router(runtime_router, prefix="/runtime", tags=["runtime"])
# P3.2: Preference signals
router.include_router(preferences_router, tags=["preferences"])
# P3.3: Longitudinal behavioral learning
router.include_router(longitudinal_router, prefix="/runtime/longitudinal", tags=["longitudinal"])
# P3.4: Behavioral Experiment Runtime v1
router.include_router(experiment_runtime_router, prefix="/experiments", tags=["experiment-runtime"])
# Retention funnel: admin visibility
router.include_router(funnel_router, prefix="/admin", tags=["retention-funnel"])
# MBAL: Action lifecycle
router.include_router(action_router, tags=["action"])
# Behavioral reconnect: re-entry engine
router.include_router(reentry_router, tags=["reentry"])
# Reality Layer V1: Scene catalog
router.include_router(scenes_router, prefix="/scenes", tags=["scenes"])
# Reality Layer V1: Analytics
router.include_router(analytics_router, prefix="/analytics", tags=["analytics"])
# Emotion Space Map: Debug endpoints (gated behind GO_NOW_DEBUG_MODE)
router.include_router(esm_debug_router, tags=["emotion-space-debug"])
# Beta funnel metrics
router.include_router(metrics_router, prefix="/metrics", tags=["beta-metrics"])
# Emotion Route Planner
router.include_router(routes_router, prefix="/routes", tags=["routes"])
# Action Intelligence Engine
router.include_router(action_intelligence_router, tags=["action-intelligence"])
