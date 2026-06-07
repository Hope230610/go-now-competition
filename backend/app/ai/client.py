"""AI client for Go Now — supports Gemini and OpenAI-compatible providers."""

import json
import time

import structlog
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
)

from app.core.config import get_settings
from app.core.exceptions import AIAnalysisError, AIRecommendationError, AISchemaError
from app.ai.parser import parse_emotion_analysis, parse_recommendation, parse_motivation_message
from app.ai.normalize import normalize_emotion_analysis, normalize_recommendation, normalize_motivation_message

logger = structlog.get_logger(__name__)

# Retryable exceptions — covers both OpenAI SDK and general network errors
_RETRYABLE_EXCEPTIONS: tuple[type[Exception], ...] = (
    TimeoutError,
    ConnectionError,
    OSError,
)


def _get_retryable_exceptions() -> tuple[type[Exception], ...]:
    """Build retryable exception tuple including optional OpenAI SDK errors."""
    extra: list[type[Exception]] = []
    try:
        from openai import (
            APITimeoutError,
            APIConnectionError,
            RateLimitError,
            InternalServerError,
        )
        extra = [APITimeoutError, APIConnectionError, RateLimitError, InternalServerError]
    except ImportError:
        pass
    return (*_RETRYABLE_EXCEPTIONS, *extra)


class GeminiClient:
    """Unified AI client — routes to Gemini or OpenAI-compatible provider."""

    def __init__(self):
        settings = get_settings()
        self._provider = settings.AI_PROVIDER
        self.model_name = settings.AI_MODEL or settings.GEMINI_MODEL
        self.timeout = settings.AI_TIMEOUT_SECONDS
        self._max_retries = settings.AI_MAX_RETRIES
        self._retry_min_wait = settings.AI_RETRY_MIN_WAIT
        self._retry_max_wait = settings.AI_RETRY_MAX_WAIT

        if self._provider == "openai_compatible":
            import httpx
            from openai import AsyncOpenAI
            self._openai_client = AsyncOpenAI(
                api_key=settings.AI_API_KEY,
                base_url=settings.AI_API_BASE_URL,
                timeout=httpx.Timeout(self.timeout, connect=10.0),
            )
            self._generate = self._generate_openai
            logger.info("ai.client.init", provider="openai_compatible", model=self.model_name, base_url=settings.AI_API_BASE_URL)
        else:
            import google.generativeai as genai
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self._gemini_model = genai.GenerativeModel(self.model_name)
            self._generate = self._generate_gemini
            logger.info("ai.client.init", provider="gemini", model=self.model_name)

    @retry(
        retry=retry_if_exception_type(_get_retryable_exceptions()),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        before_sleep=before_sleep_log(logger, "WARNING"),
        reraise=True,
    )
    async def _generate_gemini(self, prompt: str) -> str:
        response = await self._gemini_model.generate_content_async(
            prompt,
            request_options={"timeout": self.timeout},
        )
        return response.text

    @retry(
        retry=retry_if_exception_type(_get_retryable_exceptions()),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        before_sleep=before_sleep_log(logger, "WARNING"),
        reraise=True,
    )
    async def _generate_openai(self, prompt: str) -> str:
        response = await self._openai_client.chat.completions.create(
            model=self.model_name,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=4096,
        )
        return response.choices[0].message.content

    # -- Raw generation (for Spec pipeline) -----------------------------------

    async def generate_raw(self, prompt: str) -> str:
        """Send prompt and return raw AI text. No parsing or normalization."""
        return await self._generate(prompt)

    # -- Prompt-based methods (used by Spec pipeline) ----------------------

    async def analyze_emotion_from_prompt(self, prompt: str) -> dict:
        start = time.perf_counter()
        try:
            logger.info("ai.call.started", step="emotion_analysis")
            raw_text = await self._generate(prompt)
            latency_ms = int((time.perf_counter() - start) * 1000)
            result = parse_emotion_analysis(raw_text)
            result = normalize_emotion_analysis(result)
            result["latency_ms"] = latency_ms
            result["model_version"] = self.model_name
            logger.info("ai.call.completed", step="emotion_analysis", latency_ms=latency_ms)
            return result
        except (AISchemaError, AIAnalysisError):
            raise
        except (TimeoutError, ConnectionError, OSError):
            raise
        except Exception as e:
            latency_ms = int((time.perf_counter() - start) * 1000)
            logger.error("ai.call.failed", step="emotion_analysis", error=str(e), latency_ms=latency_ms)
            raise AIAnalysisError(str(e))

    async def generate_recommendation_from_prompt(self, prompt: str) -> dict:
        start = time.perf_counter()
        try:
            logger.info("ai.call.started", step="recommendation_generation")
            raw_text = await self._generate(prompt)
            latency_ms = int((time.perf_counter() - start) * 1000)
            result = parse_recommendation(raw_text)
            result = normalize_recommendation(result)
            result["latency_ms"] = latency_ms
            result["model_version"] = self.model_name
            logger.info("ai.call.completed", step="recommendation_generation", latency_ms=latency_ms)
            return result
        except (AIRecommendationError, AISchemaError):
            raise
        except (TimeoutError, ConnectionError, OSError):
            raise
        except Exception as e:
            latency_ms = int((time.perf_counter() - start) * 1000)
            logger.error("ai.call.failed", step="recommendation_generation", error=str(e), latency_ms=latency_ms)
            raise AIRecommendationError(str(e))

    async def generate_motivation_from_prompt(self, prompt: str) -> dict:
        start = time.perf_counter()
        try:
            logger.info("ai.call.started", step="motivation_generation")
            raw_text = await self._generate(prompt)
            latency_ms = int((time.perf_counter() - start) * 1000)
            result = parse_motivation_message(raw_text)
            result = normalize_motivation_message(result)
            result["latency_ms"] = latency_ms
            result["model_version"] = self.model_name
            logger.info("ai.call.completed", step="motivation_generation", latency_ms=latency_ms)
            return result
        except (AIRecommendationError, AISchemaError):
            raise
        except (TimeoutError, ConnectionError, OSError):
            raise
        except Exception as e:
            latency_ms = int((time.perf_counter() - start) * 1000)
            logger.error("ai.call.failed", step="motivation_generation", error=str(e), latency_ms=latency_ms)
            raise AIRecommendationError(f"Motivation generation failed: {e}")
