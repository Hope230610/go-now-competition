"""AttributionService — links exposure records to outcome evaluations.

Creates attribution records when outcome evaluations complete, forming the
causal chain: session → exposure → recommendation → outcome → attribution.
"""

from __future__ import annotations

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.experiment.attribution_record import AttributionRecord
from app.models.experiment.exposure_record import ExposureRecord

logger = structlog.get_logger(__name__)

# Attribution confidence weights
_WEIGHT_STATE_SNAPSHOT = 0.3
_WEIGHT_EVAL_CONFIDENCE = 0.4
_WEIGHT_TIME_PROXIMITY = 0.3

# Threshold for low-confidence flagging
LOW_CONFIDENCE_THRESHOLD = 0.3


def compute_attribution_confidence(
    *,
    has_state_snapshot: bool,
    evaluation_confidence: float,
    evaluation_window: str,
) -> float:
    """Compute attribution confidence score (0-1).

    Composite of:
    - State snapshot availability (0.3 weight)
    - Evaluation confidence from outcome evaluator (0.4 weight)
    - Time-proximity: 24h scores higher than 7d (0.3 weight)
    """
    state_score = 1.0 if has_state_snapshot else 0.0
    eval_score = max(0.0, min(1.0, evaluation_confidence))
    # 24h = 1.0, 7d = 0.6
    time_score = 1.0 if evaluation_window == "24h" else 0.6

    confidence = (
        _WEIGHT_STATE_SNAPSHOT * state_score
        + _WEIGHT_EVAL_CONFIDENCE * eval_score
        + _WEIGHT_TIME_PROXIMITY * time_score
    )
    return round(max(0.0, min(1.0, confidence)), 4)


class AttributionService:
    """Creates and queries attribution records.

    Usage:
        service = AttributionService(db)
        record = await service.create_attribution(
            exposure_record_id=123,
            outcome_evaluation_record_id=456,
            experiment_definition_id=1,
            variant_name="high_empathy",
            dimension="EMPATHY_INTENSITY",
            evaluation_window="24h",
            evaluation_confidence=0.85,
        )
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_attribution(
        self,
        *,
        exposure_record_id: int,
        outcome_evaluation_record_id: int,
        experiment_definition_id: int,
        variant_name: str,
        dimension: str,
        evaluation_window: str,
        evaluation_confidence: float = 0.0,
    ) -> AttributionRecord:
        """Create an attribution record linking exposure to outcome evaluation.

        Confidence is computed from data quality signals. The record is
        append-only — never mutated after creation.
        """
        # Load exposure record to check state snapshot availability
        exposure = await self._get_exposure(exposure_record_id)
        has_snapshot = bool(
            exposure
            and exposure.behavioral_state_snapshot
            and exposure.behavioral_state_snapshot.get("state_label")
        )

        confidence = compute_attribution_confidence(
            has_state_snapshot=has_snapshot,
            evaluation_confidence=evaluation_confidence,
            evaluation_window=evaluation_window,
        )

        record = AttributionRecord(
            exposure_record_id=exposure_record_id,
            outcome_evaluation_record_id=outcome_evaluation_record_id,
            experiment_definition_id=experiment_definition_id,
            variant_name=variant_name,
            dimension=dimension,
            evaluation_window=evaluation_window,
            attribution_confidence=confidence,
            is_low_confidence=confidence < LOW_CONFIDENCE_THRESHOLD,
        )
        self.db.add(record)
        await self.db.flush()

        logger.info(
            "attribution.created",
            exposure_id=exposure_record_id,
            outcome_id=outcome_evaluation_record_id,
            variant=variant_name,
            window=evaluation_window,
            confidence=confidence,
            is_low=record.is_low_confidence,
        )
        return record

    async def get_attributions_for_experiment(
        self,
        experiment_definition_id: int,
    ) -> list[AttributionRecord]:
        """Get all attribution records for an experiment."""
        result = await self.db.execute(
            select(AttributionRecord).where(
                AttributionRecord.experiment_definition_id == experiment_definition_id
            ).order_by(AttributionRecord.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_attributions_for_session(
        self,
        session_id: int,
    ) -> list[AttributionRecord]:
        """Get attribution records for a session via its exposure record."""
        result = await self.db.execute(
            select(AttributionRecord)
            .join(ExposureRecord, ExposureRecord.id == AttributionRecord.exposure_record_id)
            .where(ExposureRecord.session_id == session_id)
        )
        return list(result.scalars().all())

    async def _get_exposure(self, exposure_record_id: int) -> ExposureRecord | None:
        result = await self.db.execute(
            select(ExposureRecord).where(ExposureRecord.id == exposure_record_id)
        )
        return result.scalar_one_or_none()
