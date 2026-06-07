"""Go Now API — FastAPI application entry point."""

import time
import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.context import trace_id_var, request_scope
from app.core.exceptions import GoNowException
from app.core.logging import setup_logging
from app.db import engine

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(debug=settings.DEBUG)
    logger.info("app.starting", version=settings.APP_VERSION)

    # Load city registry
    from app.core.city_registry import set_city_registry, CityRegistry
    from app.db.session import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        registry = await CityRegistry.load(session)
        set_city_registry(registry)

    # Start background intervention scheduler
    from app.services.behavior.intervention_scheduler import start_scheduler
    scheduler_task = start_scheduler()

    yield

    # Stop scheduler and cleanup
    from app.services.behavior.intervention_scheduler import stop_scheduler
    stop_scheduler()
    await engine.dispose()
    logger.info("app.stopped")


settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

from app.middleware.identity import IdentityMiddleware  # noqa: E402
from app.middleware.rate_limiter import RateLimiterMiddleware  # noqa: E402

app.add_middleware(RateLimiterMiddleware)
app.add_middleware(IdentityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_middleware(request: Request, call_next):
    if request.method == "OPTIONS":
        return await call_next(request)

    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id

    log = logger.bind(trace_id=request_id, method=request.method, path=request.url.path)
    log.info("request.started")

    start = time.perf_counter()
    try:
        with request_scope(trace_id=request_id):
            response = await call_next(request)
    except Exception:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        log.error("request.failed", latency_ms=latency_ms)
        raise

    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    log.info("request.completed", status_code=response.status_code, latency_ms=latency_ms)

    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time"] = f"{latency_ms}ms"
    return response


def _add_cors_headers(request: Request, response: JSONResponse) -> JSONResponse:
    """Add CORS headers to a response — needed for exception handlers and
    middleware error paths where CORSMiddleware's response phase is bypassed."""
    origin = request.headers.get("origin", "")
    if origin in settings.CORS_ORIGINS or "*" in settings.CORS_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
    return response


@app.exception_handler(GoNowException)
async def gonow_exception_handler(request: Request, exc: GoNowException):
    trace_id = getattr(request.state, "request_id", None)
    logger.error(
        "app.error",
        code=exc.code,
        message=exc.message,
        status_code=exc.status_code,
        trace_id=trace_id,
    )
    return _add_cors_headers(request, JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "trace_id": trace_id,
            }
        },
    ))


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    trace_id = getattr(request.state, "request_id", None)
    logger.error("app.unhandled_error", error=str(exc), trace_id=trace_id, exc_info=True)
    return _add_cors_headers(request, JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred",
                "trace_id": trace_id,
            }
        },
    ))


@app.get("/health")
async def health_check():
    return {"status": "ok", "version": settings.APP_VERSION}


from app.api.v1 import router as v1_router  # noqa: E402

app.include_router(v1_router, prefix="/api/v1")
