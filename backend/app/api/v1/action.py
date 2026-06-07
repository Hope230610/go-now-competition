"""Action API endpoints — MBAL action lifecycle."""

from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import SessionNotFoundError, ValidationError
from app.db import get_async_session
from app.models.behavior.action_session import ActionState
from app.repositories.action_session import ActionSessionRepository
from app.repositories.emotion_session import EmotionSessionRepository
from app.schemas.action import (
    ActionSessionCreate,
    ActionSessionResponse,
    ActionSessionUpdate,
    ReflectionSubmit,
)
from app.services.behavior.runtime.adapter import RuntimeAdapter

logger = structlog.get_logger(__name__)

router = APIRouter()

_adapter = RuntimeAdapter()


async def _trigger_arrival_behavior_update(
    action_session,
    user_id: int,
    db: AsyncSession,
) -> None:
    """After ARRIVED: create behavior event and recompute behavior state."""
    try:
        from app.models.behavior.behavior_event import UserBehaviorEvent
        from app.services.behavior.behavior_aggregator import BehaviorAggregator
        from app.repositories.behavior_state import BehaviorStateRepository

        # Create arrival behavior event
        event = UserBehaviorEvent(
            user_id=user_id,
            session_id=action_session.emotion_session_id,
            event_type="arrival_confirmed",
            place_id=getattr(action_session, "place_id", None),
            event_data={
                "action_session_id": str(action_session.public_id),
                "place_name": action_session.place_name,
            },
        )
        db.add(event)
        await db.flush()

        # Recompute behavior state
        state_dict = await BehaviorAggregator.compute(db, user_id)
        state_repo = BehaviorStateRepository(db)
        await state_repo.upsert(user_id, **state_dict)
        await db.flush()

        logger.info("action.arrival.behavior_updated", user_id=user_id)
    except Exception as e:
        logger.warning("action.arrival.behavior_update_failed", error=str(e))


def _to_response(session) -> ActionSessionResponse:
    return ActionSessionResponse(
        action_session_id=str(session.public_id),
        action_state=session.action_state,
        place_name=session.place_name,
        navigation_opened_at=session.navigation_opened_at,
        departure_confirmed_at=session.departure_confirmed_at,
        arrival_confirmed_at=session.arrival_confirmed_at,
        abandoned_at=session.abandoned_at,
        reflected_at=session.reflected_at,
    )


@router.post(
    "/sessions/{session_id}/action",
    response_model=ActionSessionResponse,
    status_code=201,
)
async def create_action_session(
    session_id: str,
    body: ActionSessionCreate,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Create an action session when user activates the CTA.

    Idempotent: if an active action session already exists for this emotion session,
    returns the existing one.
    """
    user_id = getattr(request.state, "user_id", None)
    if user_id is None:
        raise ValidationError("User identity required")

    session_repo = EmotionSessionRepository(db)
    emotion_session = await session_repo.get_by_public_id(session_id)
    if emotion_session is None:
        raise SessionNotFoundError(session_id)

    action_repo = ActionSessionRepository(db)

    # Idempotency: check for existing active session on this emotion session
    existing = await action_repo.get_by_emotion_session(emotion_session.id)
    if existing and existing.action_state in (
        ActionState.NAVIGATING.value,
        ActionState.DEPARTED.value,
        ActionState.ARRIVED.value,
    ):
        return _to_response(existing)

    # Resolve place_id from recommendation_item_id if provided
    place_id = None
    if body.place_id:
        from app.repositories.place import PlaceRepository
        place_repo = PlaceRepository(db)
        place = await place_repo.get_by_public_id(body.place_id) if hasattr(place_repo, 'get_by_public_id') else None
        if place:
            place_id = place.id

    action_session = await action_repo.create(
        user_id=user_id,
        emotion_session_id=emotion_session.id,
        place_id=place_id,
        place_name=body.place_name,
        latitude=body.latitude,
        longitude=body.longitude,
    )
    action_session.navigation_opened_at = datetime.now(timezone.utc)
    await db.flush()

    logger.info(
        "action.session.created",
        user_id=user_id,
        action_session_id=str(action_session.public_id),
        place_name=body.place_name,
    )

    return _to_response(action_session)


@router.patch(
    "/action/{action_session_id}",
    response_model=ActionSessionResponse,
)
async def update_action_state(
    action_session_id: str,
    body: ActionSessionUpdate,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Update action session state (state machine transitions)."""
    user_id = getattr(request.state, "user_id", None)
    if user_id is None:
        raise ValidationError("User identity required")

    action_repo = ActionSessionRepository(db)
    action_session = await action_repo.get_by_public_id(action_session_id)
    if action_session is None:
        raise ValidationError(f"Action session {action_session_id} not found")

    # Validate ownership
    if action_session.user_id != user_id:
        raise ValidationError("Not your action session")

    # Parse and validate target state
    try:
        target_state = ActionState(body.action_state)
    except ValueError:
        raise ValidationError(
            f"Invalid state '{body.action_state}'. "
            f"Valid: {', '.join(s.value for s in ActionState)}"
        )

    # Attempt transition
    old_state = ActionState(action_session.action_state)
    success = await action_repo.transition_state(action_session, target_state)
    if not success:
        raise ValidationError(
            f"Cannot transition from {action_session.action_state} to {target_state.value}"
        )

    # Delegate signal pipeline to RuntimeAdapter (kernel or fallback)
    await _adapter.handle_transition(action_session, old_state, target_state, db)

    # On ARRIVED: auto-create feedback and recompute behavior state
    if target_state == ActionState.ARRIVED:
        await _trigger_arrival_behavior_update(action_session, user_id, db)

    logger.info(
        "action.state.transitioned",
        user_id=user_id,
        action_session_id=action_session_id,
        target_state=target_state.value,
    )

    return _to_response(action_session)


@router.post(
    "/action/{action_session_id}/reflection",
    response_model=ActionSessionResponse,
)
async def submit_reflection(
    action_session_id: str,
    body: ReflectionSubmit,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """Submit optional reflection after arrival."""
    user_id = getattr(request.state, "user_id", None)
    if user_id is None:
        raise ValidationError("User identity required")

    action_repo = ActionSessionRepository(db)
    action_session = await action_repo.get_by_public_id(action_session_id)
    if action_session is None:
        raise ValidationError(f"Action session {action_session_id} not found")

    if action_session.user_id != user_id:
        raise ValidationError("Not your action session")

    # Store reflection text in metadata
    if action_session.metadata_ is None:
        action_session.metadata_ = {}
    if body.text:
        action_session.metadata_["reflection_text"] = body.text

    # Transition to REFLECTED (valid from ARRIVED)
    if action_session.action_state in (ActionState.ARRIVED.value, ActionState.DEPARTED.value):
        old_state = ActionState(action_session.action_state)
        await action_repo.transition_state(action_session, ActionState.REFLECTED)

        # Delegate signal pipeline to RuntimeAdapter (kernel or fallback)
        await _adapter.handle_transition(action_session, old_state, ActionState.REFLECTED, db)
    elif action_session.action_state == ActionState.REFLECTED.value:
        # Already reflected — just update metadata
        await db.flush()

    logger.info(
        "action.reflection.submitted",
        user_id=user_id,
        action_session_id=action_session_id,
        has_text=body.text is not None,
    )

    return _to_response(action_session)
