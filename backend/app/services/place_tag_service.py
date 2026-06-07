"""PlaceTagService — contextual attribute management for places (P2)."""

from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.place_tag import PlaceTagRepository

logger = structlog.get_logger(__name__)


class PlaceTagService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self._repo = PlaceTagRepository(db)

    async def update_tags(self, place_id: int, attrs: dict) -> dict | None:
        """Update contextual attributes for a place's emotion association.

        Pydantic validation happens at the API layer.
        Returns the updated attrs dict, or None if place has no PlaceEmotion.
        """
        pe = await self._repo.update_contextual_attrs(place_id, attrs)
        if pe is None:
            return None

        logger.info(
            "place.tags.updated",
            place_id=place_id,
            attrs=attrs,
        )
        return pe.contextual_attrs

    async def get_tags(self, place_id: int) -> dict | None:
        return await self._repo.get_contextual_attrs(place_id)

    async def apply_feedback_tags(
        self, place_id: int, feedback_signals: dict
    ) -> dict | None:
        """Apply feedback-driven tag updates with recency weighting.

        feedback_signals: dict of attribute_name -> list of (value, recency_weight)
        Updates are additive — only mentioned attributes are changed.
        """
        current = await self._repo.get_contextual_attrs(place_id) or {}
        updated = dict(current)

        for attr_name, signals in feedback_signals.items():
            if not signals:
                continue

            # Recency-weighted voting
            votes: dict[str, float] = {}
            for value, weight in signals:
                votes[value] = votes.get(value, 0.0) + weight

            if votes:
                best_value = max(votes, key=votes.get)
                updated[attr_name] = best_value

        if updated != current:
            await self._repo.update_contextual_attrs(place_id, updated)
            logger.info(
                "place.tags.feedback_updated",
                place_id=place_id,
                changes={k: v for k, v in updated.items() if current.get(k) != v},
            )

        return updated
