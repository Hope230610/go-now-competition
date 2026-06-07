"""RouteExecutionGuard -- SLA budget and dependency degradation helpers."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TypeVar

import structlog

from app.core.config import get_settings

logger = structlog.get_logger(__name__)

T = TypeVar("T")


@dataclass
class RouteExecutionGuard:
    """Tracks the route delivery budget and optional dependency status."""

    total_budget_seconds: float = 8.0
    start_time: float = field(default_factory=time.monotonic)
    degraded_reasons: list[str] = field(default_factory=list)
    dependency_status: dict[str, str] = field(default_factory=dict)

    def elapsed_ms(self) -> int:
        return int((time.monotonic() - self.start_time) * 1000)

    def remaining_seconds(self) -> float:
        elapsed = time.monotonic() - self.start_time
        return max(0.0, self.total_budget_seconds - elapsed)

    def step_timeout(self, requested_seconds: float) -> float:
        return max(0.01, min(requested_seconds, self.remaining_seconds()))

    def mark_degraded(self, step: str, reason: str) -> None:
        message = f"{step}:{reason}"
        if message not in self.degraded_reasons:
            self.degraded_reasons.append(message)
        self.dependency_status[step] = reason
        logger.info(
            "route.guard.degraded",
            step=step,
            reason=reason,
            elapsed_ms=self.elapsed_ms(),
        )

    def can_use_ai(self) -> bool:
        settings = get_settings()
        if settings.AI_PROVIDER == "openai_compatible":
            ok = bool(settings.AI_API_KEY and settings.AI_API_BASE_URL)
        else:
            ok = bool(settings.GEMINI_API_KEY)
        if not ok:
            self.mark_degraded("gemini", "missing_api_key")
        else:
            self.dependency_status.setdefault("gemini", "available")
        return ok

    def can_use_amap(self) -> bool:
        ok = bool(get_settings().AMAP_API_KEY)
        if not ok:
            self.mark_degraded("amap", "missing_api_key")
        else:
            self.dependency_status.setdefault("amap", "available")
        return ok

    async def run(
        self,
        step: str,
        operation: Callable[[], Awaitable[T]],
        *,
        timeout_seconds: float,
        fallback: T,
    ) -> T:
        """Run an operation within remaining SLA budget, returning fallback on failure."""

        timeout = self.step_timeout(timeout_seconds)
        if timeout <= 0.01:
            self.mark_degraded(step, "budget_exhausted")
            return fallback

        started = time.monotonic()
        try:
            result = await asyncio.wait_for(operation(), timeout=timeout)
            self.dependency_status[step] = "ok"
            return result
        except TimeoutError:
            self.mark_degraded(step, "timeout")
            return fallback
        except Exception as exc:
            self.mark_degraded(step, f"error:{type(exc).__name__}")
            logger.debug(
                "route.guard.step_failed",
                step=step,
                error=str(exc),
                elapsed_ms=int((time.monotonic() - started) * 1000),
            )
            return fallback
