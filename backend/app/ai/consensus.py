"""Multi-model consensus provider configuration.

Reads AI_CONSENSUS_PROVIDERS env var (JSON array) to configure
multiple AI providers for parallel emotion evaluation.
Falls back to single-provider mode when unconfigured.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

import structlog

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class ConsensusProvider:
    """Configuration for a single AI provider in the consensus pool."""

    name: str
    provider_type: str  # "gemini", "openai_compatible"
    api_key_env: str  # env var name containing the API key
    model_id: str
    enabled: bool = True

    @property
    def api_key(self) -> str | None:
        """Read API key from environment. Returns None if not set."""
        return os.environ.get(self._resolve_env_name())

    def _resolve_env_name(self) -> str:
        """Resolve the actual env var name.

        api_key_env can be either a direct env var name or a settings-style
        reference. Try the literal name first, then uppercase.
        """
        val = os.environ.get(self.api_key_env)
        if val is not None:
            return self.api_key_env
        return self.api_key_env.upper()


def load_consensus_providers() -> list[ConsensusProvider]:
    """Load consensus providers from AI_CONSENSUS_PROVIDERS env var.

    Expected format: JSON array of objects with keys:
      name, provider_type, api_key_env, model_id, enabled (optional)

    Returns empty list when env var is unset or empty — caller should
    fall back to single-provider mode.
    """
    raw = os.environ.get("AI_CONSENSUS_PROVIDERS", "").strip()
    if not raw:
        return []

    try:
        entries = json.loads(raw)
    except json.JSONDecodeError as e:
        logger.warning("consensus.providers.parse_failed", error=str(e))
        return []

    if not isinstance(entries, list):
        logger.warning("consensus.providers.not_a_list")
        return []

    providers: list[ConsensusProvider] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        name = entry.get("name")
        provider_type = entry.get("provider_type")
        api_key_env = entry.get("api_key_env")
        model_id = entry.get("model_id")
        if not all([name, provider_type, api_key_env, model_id]):
            logger.warning("consensus.provider.missing_fields", entry=entry)
            continue
        providers.append(ConsensusProvider(
            name=str(name),
            provider_type=str(provider_type),
            api_key_env=str(api_key_env),
            model_id=str(model_id),
            enabled=entry.get("enabled", True),
        ))

    enabled = [p for p in providers if p.enabled]
    logger.info(
        "consensus.providers.loaded",
        total=len(providers),
        enabled=len(enabled),
        names=[p.name for p in enabled],
    )
    return enabled
