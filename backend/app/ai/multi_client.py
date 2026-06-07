"""Multi-model client — parallel invocation across multiple AI providers.

Wraps multiple GeminiClient instances (one per consensus provider)
and invokes them concurrently via asyncio.gather with per-provider
independent timeouts.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

import structlog

from app.ai.client import GeminiClient
from app.ai.consensus import ConsensusProvider, load_consensus_providers

logger = structlog.get_logger(__name__)


@dataclass
class ProviderResult:
    """Result from a single provider invocation."""

    provider_name: str
    model_id: str
    response_text: str = ""
    latency_ms: int = 0
    error: str | None = None
    success: bool = True


class MultiModelClient:
    """Invokes multiple AI providers in parallel for consensus evaluation.

    Each provider gets an independent timeout. Providers that fail or
    timeout are reported but do not block successful providers.

    Usage:
        client = MultiModelClient()
        if client.available:
            results = await client.invoke_parallel(prompt, timeout_s=5)
    """

    def __init__(self, providers: list[ConsensusProvider] | None = None) -> None:
        self._providers = providers if providers is not None else load_consensus_providers()
        self._clients: dict[str, GeminiClient] = {}
        self._init_clients()

    def _init_clients(self) -> None:
        """Initialize GeminiClient instances for each enabled provider."""
        for p in self._providers:
            if not p.enabled:
                continue
            api_key = p.api_key
            if not api_key:
                logger.warning("consensus.client.no_api_key", provider=p.name)
                continue
            try:
                # Create a GeminiClient that routes to this provider
                # We use the existing GeminiClient with provider-specific config
                client = self._create_provider_client(p, api_key)
                self._clients[p.name] = client
            except Exception as e:
                logger.warning("consensus.client.init_failed", provider=p.name, error=str(e))

        logger.info(
            "consensus.clients.initialized",
            count=len(self._clients),
            names=list(self._clients.keys()),
        )

    @staticmethod
    def _create_provider_client(provider: ConsensusProvider, api_key: str) -> GeminiClient:
        """Create a GeminiClient configured for a specific provider.

        Uses env var override pattern: temporarily set the relevant env vars,
        create the client, then restore.
        """
        # Map provider_type to GeminiClient initialization
        if provider.provider_type == "gemini":
            import os
            # Set env vars for this provider
            old_key = os.environ.get("GEMINI_API_KEY")
            old_model = os.environ.get("GEMINI_MODEL")
            old_provider = os.environ.get("AI_PROVIDER")
            old_ai_model = os.environ.get("AI_MODEL")
            try:
                os.environ["GEMINI_API_KEY"] = api_key
                os.environ["GEMINI_MODEL"] = provider.model_id
                os.environ.pop("AI_PROVIDER", None)
                os.environ.pop("AI_MODEL", None)
                # Force re-read of settings by creating fresh client
                from app.core.config import get_settings
                settings = get_settings()
                settings.GEMINI_API_KEY = api_key
                settings.GEMINI_MODEL = provider.model_id
                settings.AI_PROVIDER = "gemini"
                settings.AI_MODEL = ""
                return GeminiClient()
            finally:
                # Restore env vars
                if old_key is not None:
                    os.environ["GEMINI_API_KEY"] = old_key
                else:
                    os.environ.pop("GEMINI_API_KEY", None)
                if old_model is not None:
                    os.environ["GEMINI_MODEL"] = old_model
                else:
                    os.environ.pop("GEMINI_MODEL", None)
                if old_provider is not None:
                    os.environ["AI_PROVIDER"] = old_provider
                else:
                    os.environ.pop("AI_PROVIDER", None)
                if old_ai_model is not None:
                    os.environ["AI_MODEL"] = old_ai_model
                else:
                    os.environ.pop("AI_MODEL", None)
        elif provider.provider_type == "openai_compatible":
            import os
            old_key = os.environ.get("AI_API_KEY")
            old_model = os.environ.get("AI_MODEL")
            old_provider = os.environ.get("AI_PROVIDER")
            try:
                os.environ["AI_API_KEY"] = api_key
                os.environ["AI_MODEL"] = provider.model_id
                os.environ["AI_PROVIDER"] = "openai_compatible"
                from app.core.config import get_settings
                settings = get_settings()
                settings.AI_API_KEY = api_key
                settings.AI_MODEL = provider.model_id
                settings.AI_PROVIDER = "openai_compatible"
                return GeminiClient()
            finally:
                if old_key is not None:
                    os.environ["AI_API_KEY"] = old_key
                else:
                    os.environ.pop("AI_API_KEY", None)
                if old_model is not None:
                    os.environ["AI_MODEL"] = old_model
                else:
                    os.environ.pop("AI_MODEL", None)
                if old_provider is not None:
                    os.environ["AI_PROVIDER"] = old_provider
                else:
                    os.environ.pop("AI_PROVIDER", None)
        else:
            raise ValueError(f"Unknown provider type: {provider.provider_type}")

    @property
    def available(self) -> bool:
        """True if at least 2 providers are available for consensus."""
        return len(self._clients) >= 2

    @property
    def provider_count(self) -> int:
        """Number of initialized providers."""
        return len(self._clients)

    async def invoke_parallel(
        self,
        prompt: str,
        timeout_s: float = 5.0,
    ) -> list[ProviderResult]:
        """Invoke all providers in parallel with independent timeouts.

        Args:
            prompt: The prompt to send to all providers
            timeout_s: Per-provider timeout in seconds

        Returns:
            List of ProviderResult, one per provider (including failures)
        """
        if not self._clients:
            return []

        tasks = [
            self._invoke_one(name, client, prompt, timeout_s)
            for name, client in self._clients.items()
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        provider_results: list[ProviderResult] = []
        for i, result in enumerate(results):
            name = list(self._clients.keys())[i]
            provider = next((p for p in self._providers if p.name == name), None)
            model_id = provider.model_id if provider else "unknown"

            if isinstance(result, Exception):
                provider_results.append(ProviderResult(
                    provider_name=name,
                    model_id=model_id,
                    success=False,
                    error=f"{type(result).__name__}: {result}",
                ))
            else:
                provider_results.append(result)

        return provider_results

    async def _invoke_one(
        self,
        name: str,
        client: GeminiClient,
        prompt: str,
        timeout_s: float,
    ) -> ProviderResult:
        """Invoke a single provider with timeout."""
        start = time.perf_counter()
        try:
            response = await asyncio.wait_for(
                client.generate_raw(prompt),
                timeout=timeout_s,
            )
            latency_ms = int((time.perf_counter() - start) * 1000)
            return ProviderResult(
                provider_name=name,
                model_id=client.model_name,
                response_text=response,
                latency_ms=latency_ms,
                success=True,
            )
        except asyncio.TimeoutError:
            latency_ms = int((time.perf_counter() - start) * 1000)
            return ProviderResult(
                provider_name=name,
                model_id=client.model_name,
                success=False,
                error=f"timeout after {timeout_s}s",
                latency_ms=latency_ms,
            )
        except Exception as e:
            latency_ms = int((time.perf_counter() - start) * 1000)
            return ProviderResult(
                provider_name=name,
                model_id=client.model_name,
                success=False,
                error=f"{type(e).__name__}: {e}",
                latency_ms=latency_ms,
            )
