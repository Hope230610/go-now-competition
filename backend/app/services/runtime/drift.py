"""Prompt drift detection — hash-based drift detection for compiled prompts.

Computes SHA-256 hashes of compiled prompts and user inputs, enabling
detection of prompt drift (same input → different prompt across sessions).
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


def compute_prompt_hash(compiled_prompt: str) -> str:
    """Compute SHA-256 hash of a compiled prompt string."""
    return hashlib.sha256(compiled_prompt.encode("utf-8")).hexdigest()


def compute_input_hash(user_input: str, behavioral_context: str = "") -> str:
    """Compute SHA-256 hash of (user_input + behavioral_context).

    Two sessions with identical input and behavioral context should
    produce the same input_hash. If the compiled prompt differs,
    that indicates drift.
    """
    combined = f"{user_input}||{behavioral_context}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


async def detect_drift(
    db: AsyncSession,
    user_id: int,
    current_input_hash: str,
    current_prompt_hash: str,
) -> bool:
    """Detect prompt drift by comparing current hashes with recent history.

    Returns True if drift is detected (same input_hash, different prompt_hash).
    """
    from app.models.runtime.prompt_drift_snapshot import PromptDriftSnapshot

    # Look for recent snapshots with same input_hash
    result = await db.execute(
        select(PromptDriftSnapshot)
        .where(
            PromptDriftSnapshot.user_id == user_id,
            PromptDriftSnapshot.input_hash == current_input_hash,
        )
        .order_by(PromptDriftSnapshot.recorded_at.desc())
        .limit(5)
    )
    recent = list(result.scalars().all())

    for snapshot in recent:
        if snapshot.prompt_hash != current_prompt_hash:
            logger.warning(
                "prompt_drift.detected",
                user_id=user_id,
                old_hash=snapshot.prompt_hash[:16],
                new_hash=current_prompt_hash[:16],
                input_hash=current_input_hash[:16],
            )
            return True

    return False


async def record_drift_snapshot(
    db: AsyncSession,
    *,
    session_id: int,
    user_id: int,
    compiled_prompt: str,
    user_input: str,
    behavioral_context: str = "",
) -> None:
    """Record a prompt drift snapshot for a session.

    Called once per pipeline execution.
    """
    from app.models.runtime.prompt_drift_snapshot import PromptDriftSnapshot

    prompt_hash = compute_prompt_hash(compiled_prompt)
    input_hash = compute_input_hash(user_input, behavioral_context)

    # Check for drift
    is_drift = await detect_drift(db, user_id, input_hash, prompt_hash)

    snapshot = PromptDriftSnapshot(
        session_id=session_id,
        user_id=user_id,
        prompt_hash=prompt_hash,
        input_hash=input_hash,
        is_drift=is_drift,
    )
    db.add(snapshot)
    await db.flush()

    logger.info(
        "drift_snapshot.recorded",
        session_id=session_id,
        user_id=user_id,
        prompt_hash=prompt_hash[:16],
        input_hash=input_hash[:16],
        is_drift=is_drift,
    )
