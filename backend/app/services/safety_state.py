"""Safety State Service — cross-session crisis protection management.

Loads and updates SafetyState records to enforce elevated protection
on subsequent sessions after crisis events.

Elevation rules:
- 1 crisis → ELEVATED (stricter constraints, suppressed motivation)
- 2+ crises in 24h → LOCKED (all requests return crisis response)
- No crisis for 7 days → NONE (full reset)
"""

from datetime import datetime, timezone, timedelta

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums.safety_level import SafetyLevel
from app.models.safety.safety_state import SafetyState

logger = structlog.get_logger(__name__)

# Configuration constants
CRISIS_LOCK_THRESHOLD = 2       # crises in 24h to trigger LOCKED
CRISIS_LOCK_WINDOW_HOURS = 24   # window for counting crises
ELEVATION_DECAY_DAYS = 7        # days without crisis to reset to NONE


async def load_safety_state(
    db: AsyncSession,
    device_id: str,
) -> SafetyState:
    """Load or create safety state for a device.

    Returns the existing SafetyState record, or creates a new one
    with safety_level=NONE.
    """
    result = await db.execute(
        select(SafetyState).where(SafetyState.device_id == device_id)
    )
    state = result.scalar_one_or_none()

    if state is None:
        state = SafetyState(
            device_id=device_id,
            safety_level=SafetyLevel.NONE,
            crisis_count=0,
            crisis_count_24h=0,
        )
        db.add(state)
        await db.flush()

    return state


async def update_safety_state_on_crisis(
    db: AsyncSession,
    safety_state: SafetyState,
) -> SafetyState:
    """Update safety state after a crisis event is detected.

    Increments crisis counts and evaluates whether to escalate
    the safety level.

    Returns the updated SafetyState.
    """
    now = datetime.now(timezone.utc)

    # Increment total crisis count
    safety_state.crisis_count += 1
    safety_state.last_crisis_at = now

    # Recalculate 24h crisis count
    window_start = now - timedelta(hours=CRISIS_LOCK_WINDOW_HOURS)
    if safety_state.last_crisis_at and safety_state.last_crisis_at >= window_start:
        safety_state.crisis_count_24h += 1
    else:
        # Reset 24h count if last crisis was outside window
        safety_state.crisis_count_24h = 1

    # Evaluate escalation
    if safety_state.crisis_count_24h >= CRISIS_LOCK_THRESHOLD:
        safety_state.safety_level = SafetyLevel.LOCKED
        safety_state.locked_at = now
        logger.warning(
            "safety.escalated_to_locked",
            device_id=safety_state.device_id,
            crisis_count_24h=safety_state.crisis_count_24h,
        )
    elif safety_state.safety_level == SafetyLevel.NONE:
        safety_state.safety_level = SafetyLevel.ELEVATED
        safety_state.elevated_until = now + timedelta(days=ELEVATION_DECAY_DAYS)
        logger.info(
            "safety.escalated_to_elevated",
            device_id=safety_state.device_id,
        )

    await db.flush()
    return safety_state


async def check_and_decay_safety_state(
    db: AsyncSession,
    safety_state: SafetyState,
) -> SafetyState:
    """Check if safety state should decay back to NONE.

    Called on each request. If no crisis in ELEVATION_DECAY_DAYS,
    resets to NONE.
    """
    now = datetime.now(timezone.utc)

    if safety_state.safety_level == SafetyLevel.NONE:
        return safety_state

    # Check if decay period has elapsed since last crisis
    if safety_state.last_crisis_at:
        days_since = (now - safety_state.last_crisis_at).days
        if days_since >= ELEVATION_DECAY_DAYS:
            old_level = safety_state.safety_level
            safety_state.safety_level = SafetyLevel.NONE
            safety_state.crisis_count_24h = 0
            safety_state.elevated_until = None
            safety_state.locked_at = None
            logger.info(
                "safety.decayed_to_none",
                device_id=safety_state.device_id,
                old_level=old_level,
                days_since_crisis=days_since,
            )
            await db.flush()

    return safety_state
