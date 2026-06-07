"""Rate limiter middleware — in-memory token bucket per device_id.

Limits: 10 requests/minute sustained, burst of 3 requests per 10 seconds.
On limit: HTTP 429 with Retry-After header.
"""

import time
import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = structlog.get_logger(__name__)

# Rate limit configuration
RATE_LIMIT_PER_MINUTE = 10
BURST_LIMIT = 3
BURST_WINDOW_SECONDS = 10


class _TokenBucket:
    """Simple token bucket for rate limiting."""

    def __init__(self, capacity: int, refill_rate: float):
        self.capacity = capacity
        self.refill_rate = refill_rate  # tokens per second
        self.tokens = capacity
        self.last_refill = time.monotonic()

    def consume(self) -> bool:
        """Try to consume a token. Returns True if allowed."""
        now = time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now

        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """In-memory rate limiter per device_id.

    Two tiers:
    - Sustained: 10 requests per 60 seconds (token bucket)
    - Burst: 3 requests per 10 seconds (separate bucket)
    """

    def __init__(self, app):
        super().__init__(app)
        self._buckets: dict[str, dict[str, _TokenBucket]] = {}

    def _get_buckets(self, device_id: str) -> dict[str, _TokenBucket]:
        if device_id not in self._buckets:
            self._buckets[device_id] = {
                "sustained": _TokenBucket(
                    capacity=RATE_LIMIT_PER_MINUTE,
                    refill_rate=RATE_LIMIT_PER_MINUTE / 60.0,
                ),
                "burst": _TokenBucket(
                    capacity=BURST_LIMIT,
                    refill_rate=BURST_LIMIT / BURST_WINDOW_SECONDS,
                ),
            }
        return self._buckets[device_id]

    async def dispatch(self, request: Request, call_next):
        # Only rate-limit the analyze endpoint
        if request.url.path != "/api/v1/sessions/analyze" or request.method != "POST":
            return await call_next(request)

        device_id = request.headers.get("X-Device-ID", "")
        if not device_id:
            return await call_next(request)

        buckets = self._get_buckets(device_id)

        # Check burst limit first (more restrictive)
        if not buckets["burst"].consume():
            logger.warning("rate_limit.burst_exceeded", device_id=device_id)
            return JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "请求过于频繁，请稍后再试",
                    }
                },
                headers={"Retry-After": str(BURST_WINDOW_SECONDS)},
            )

        # Check sustained limit
        if not buckets["sustained"].consume():
            retry_after = int(60 / RATE_LIMIT_PER_MINUTE) + 1
            logger.warning("rate_limit.sustained_exceeded", device_id=device_id)
            return JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "请求过于频繁，请稍后再试",
                    }
                },
                headers={"Retry-After": str(retry_after)},
            )

        return await call_next(request)
