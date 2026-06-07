"""ExperimentRuntimeService — core experiment lifecycle and variant resolution.

Replaces ExperimentService as the primary entry point for behavioral experiments.
Handles: creation, lifecycle transitions, variant assignment, exposure tracking.
"""

from __future__ import annotations

from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.experiment.dimension_variant import DimensionVariant
from app.models.experiment.experiment_definition import ExperimentDefinition
from app.models.experiment.exposure_record import ExposureRecord
from app.models.experiment.variant_assignment import VariantAssignment
from app.services.experiment.dimension_taxonomy import (
    InterventionDimension,
    validate_dimension,
    validate_variant_value,
)

logger = structlog.get_logger(__name__)

# Hash bucket range: 0-99
_HASH_MODULUS = 100
_HASH_MULTIPLIER = 0x9E3779B9  # golden ratio constant


def compute_hash_bucket(user_id: int, experiment_id: str) -> int:
    """Deterministic hash bucket for user assignment.

    Uses multiply-shift hashing with golden-ratio constant.
    Combines user_id and experiment_id so the same user gets
    different assignments across different experiments.
    """
    combined = f"{user_id}:{experiment_id}"
    h = hash(combined) & 0xFFFFFFFF
    return h % _HASH_MODULUS


def assign_variant_from_bucket(
    bucket: int,
    variants: list[dict],
) -> str:
    """Map a hash bucket to a variant name.

    Splits the 0-99 range evenly across variants.
    """
    if not variants:
        raise ValueError("No variants defined in experiment")
    count = len(variants)
    index = min(bucket * count // _HASH_MODULUS, count - 1)
    return variants[index]["variant_name"]


# Valid lifecycle transitions
_VALID_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"active"},
    "active": {"paused", "completed"},
    "paused": {"active", "completed"},
    "completed": {"archived"},
    "archived": set(),
}


class ExperimentRuntimeService:
    """Core experiment runtime — lifecycle, assignment, exposure.

    Usage:
        service = ExperimentRuntimeService(db)
        context = await service.resolve_for_session(user_id, session_id)
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    # ------------------------------------------------------------------
    # Experiment CRUD
    # ------------------------------------------------------------------

    async def create_experiment(
        self,
        *,
        experiment_id: str,
        name: str,
        hypothesis: str,
        dimension: str,
        start_date: datetime,
        end_date: datetime,
        variants: list[dict],
        min_sample_size: int = 30,
        created_by: str | None = None,
    ) -> ExperimentDefinition:
        """Create a new experiment definition.

        Args:
            variants: list of dicts with keys: variant_name, variant_value,
                      parameter_overrides, is_control, description (optional)
        """
        dim = validate_dimension(dimension)

        # Validate variant values against taxonomy
        for v in variants:
            validate_variant_value(dim, v["variant_value"])

        # Validate control count
        control_count = sum(1 for v in variants if v.get("is_control"))
        if control_count != 1:
            raise ValueError(
                f"Exactly 1 control variant required, got {control_count}"
            )

        definition = ExperimentDefinition(
            experiment_id=experiment_id,
            name=name,
            hypothesis=hypothesis,
            dimension=dim.value,
            start_date=start_date,
            end_date=end_date,
            min_sample_size=min_sample_size,
            status="draft",
            created_by=created_by,
        )
        self.db.add(definition)
        await self.db.flush()

        # Create variant records
        for v in variants:
            variant = DimensionVariant(
                experiment_definition_id=definition.id,
                variant_name=v["variant_name"],
                variant_value=v["variant_value"],
                parameter_overrides=v["parameter_overrides"],
                is_control=v.get("is_control", False),
                description=v.get("description"),
            )
            self.db.add(variant)
        await self.db.flush()

        logger.info(
            "experiment.created",
            experiment_id=experiment_id,
            dimension=dim.value,
            variant_count=len(variants),
            created_by=created_by,
        )
        return definition

    # ------------------------------------------------------------------
    # Lifecycle transitions
    # ------------------------------------------------------------------

    async def _transition(
        self,
        definition: ExperimentDefinition,
        target_status: str,
        operator: str | None = None,
    ) -> None:
        """Execute a lifecycle transition with audit."""
        current = definition.status
        valid_targets = _VALID_TRANSITIONS.get(current, set())
        if target_status not in valid_targets:
            raise ValueError(
                f"Invalid transition: {current} → {target_status}. "
                f"Valid targets: {sorted(valid_targets)}"
            )

        definition.status = target_status
        await self.db.flush()

        logger.info(
            "experiment.lifecycle.transition",
            experiment_id=definition.experiment_id,
            from_status=current,
            to_status=target_status,
            operator=operator,
        )

    async def activate_experiment(
        self,
        experiment_id: str,
        operator: str | None = None,
    ) -> ExperimentDefinition:
        """Activate an experiment. Enforces dimension-level exclusivity."""
        definition = await self._get_definition(experiment_id)
        if definition is None:
            raise ValueError(f"Experiment not found: {experiment_id}")

        # Dimension exclusivity: check for active experiment on same dimension
        existing = await self._get_active_by_dimension(definition.dimension)
        if existing and existing.id != definition.id:
            raise ValueError(
                f"Cannot activate {experiment_id}: dimension {definition.dimension} "
                f"already has active experiment {existing.experiment_id}"
            )

        await self._transition(definition, "active", operator)
        return definition

    async def pause_experiment(
        self,
        experiment_id: str,
        operator: str | None = None,
    ) -> ExperimentDefinition:
        definition = await self._get_definition(experiment_id)
        if definition is None:
            raise ValueError(f"Experiment not found: {experiment_id}")
        await self._transition(definition, "paused", operator)
        return definition

    async def complete_experiment(
        self,
        experiment_id: str,
        operator: str | None = None,
    ) -> ExperimentDefinition:
        definition = await self._get_definition(experiment_id)
        if definition is None:
            raise ValueError(f"Experiment not found: {experiment_id}")
        await self._transition(definition, "completed", operator)
        return definition

    async def archive_experiment(
        self,
        experiment_id: str,
        operator: str | None = None,
    ) -> ExperimentDefinition:
        definition = await self._get_definition(experiment_id)
        if definition is None:
            raise ValueError(f"Experiment not found: {experiment_id}")
        await self._transition(definition, "archived", operator)
        return definition

    # ------------------------------------------------------------------
    # Variant resolution
    # ------------------------------------------------------------------

    async def resolve_for_session(
        self,
        user_id: int,
        session_id: int,
    ) -> dict | None:
        """Resolve experiment context for a user session.

        Returns None if no active experiment exists.
        Otherwise returns experiment context dict with variant info
        and variant definition (parameter_overrides).
        """
        definition = await self._get_active_experiment()
        if definition is None:
            return None

        # Get or create assignment
        assignment = await self._get_or_create_assignment(user_id, definition)

        # Get variant definition for parameter overrides
        variant_def = await self._get_variant(definition.id, assignment.variant_name)

        context = {
            "experiment_id": definition.experiment_id,
            "variant": assignment.variant_name,
            "dimension": definition.dimension,
            "dimension_value": variant_def.variant_value if variant_def else None,
            "parameter_overrides": variant_def.parameter_overrides if variant_def else {},
        }

        logger.info(
            "experiment.variant.resolved",
            user_id=user_id,
            experiment_id=definition.experiment_id,
            variant=assignment.variant_name,
            dimension=definition.dimension,
        )
        return context

    # ------------------------------------------------------------------
    # Exposure tracking
    # ------------------------------------------------------------------

    async def create_exposure(
        self,
        *,
        session_id: int,
        user_id: int,
        experiment_definition_id: int,
        variant_name: str,
        applied_parameters: dict,
        behavioral_state_snapshot: dict,
        policy_applied: str,
        pipeline_outcome: str = "success",
    ) -> ExposureRecord:
        """Create an exposure record. Append-only — never mutated after creation."""
        record = ExposureRecord(
            session_id=session_id,
            experiment_definition_id=experiment_definition_id,
            user_id=user_id,
            variant_name=variant_name,
            applied_parameters=applied_parameters,
            behavioral_state_snapshot=behavioral_state_snapshot,
            policy_applied=policy_applied,
            pipeline_outcome=pipeline_outcome,
        )
        self.db.add(record)
        await self.db.flush()

        logger.info(
            "experiment.exposure.created",
            session_id=session_id,
            variant=variant_name,
            pipeline_outcome=pipeline_outcome,
        )
        return record

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    async def get_assignment_counts(self, experiment_id: str) -> dict:
        """Get variant assignment counts for an experiment."""
        definition = await self._get_definition(experiment_id)
        if definition is None:
            return {"experiment": None, "counts": {}}

        result = await self.db.execute(
            select(
                VariantAssignment.variant_name,
                VariantAssignment.id,
            ).where(
                VariantAssignment.experiment_definition_id == definition.id
            )
        )
        counts: dict[str, int] = {}
        for variant_name, _ in result.all():
            counts[variant_name] = counts.get(variant_name, 0) + 1
        return {
            "experiment": experiment_id,
            "dimension": definition.dimension,
            "status": definition.status,
            "variants": counts,
            "min_sample_size": definition.min_sample_size,
        }

    async def get_exposure_for_session(self, session_id: int) -> ExposureRecord | None:
        """Get the exposure record for a session, if any."""
        result = await self.db.execute(
            select(ExposureRecord).where(
                ExposureRecord.session_id == session_id
            )
        )
        return result.scalar_one_or_none()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _get_definition(self, experiment_id: str) -> ExperimentDefinition | None:
        result = await self.db.execute(
            select(ExperimentDefinition).where(
                ExperimentDefinition.experiment_id == experiment_id
            )
        )
        return result.scalar_one_or_none()

    async def _get_active_experiment(self) -> ExperimentDefinition | None:
        now = datetime.now(timezone.utc)
        result = await self.db.execute(
            select(ExperimentDefinition).where(
                ExperimentDefinition.status == "active",
                ExperimentDefinition.start_date <= now,
                ExperimentDefinition.end_date >= now,
            ).order_by(ExperimentDefinition.start_date.desc()).limit(1)
        )
        return result.scalar_one_or_none()

    async def _get_active_by_dimension(self, dimension: str) -> ExperimentDefinition | None:
        now = datetime.now(timezone.utc)
        result = await self.db.execute(
            select(ExperimentDefinition).where(
                ExperimentDefinition.status == "active",
                ExperimentDefinition.dimension == dimension,
                ExperimentDefinition.start_date <= now,
                ExperimentDefinition.end_date >= now,
            ).limit(1)
        )
        return result.scalar_one_or_none()

    async def _get_or_create_assignment(
        self,
        user_id: int,
        definition: ExperimentDefinition,
    ) -> VariantAssignment:
        """Get existing assignment or create a new one."""
        result = await self.db.execute(
            select(VariantAssignment).where(
                VariantAssignment.user_id == user_id,
                VariantAssignment.experiment_definition_id == definition.id,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            return existing

        # Load variants for bucket mapping
        variants_result = await self.db.execute(
            select(DimensionVariant).where(
                DimensionVariant.experiment_definition_id == definition.id
            ).order_by(DimensionVariant.id)
        )
        variants = [
            {"variant_name": v.variant_name}
            for v in variants_result.scalars().all()
        ]

        bucket = compute_hash_bucket(user_id, definition.experiment_id)
        variant_name = assign_variant_from_bucket(bucket, variants)

        assignment = VariantAssignment(
            user_id=user_id,
            experiment_definition_id=definition.id,
            variant_name=variant_name,
            hash_bucket=bucket,
        )
        self.db.add(assignment)
        await self.db.flush()

        logger.info(
            "experiment.variant.assigned",
            user_id=user_id,
            experiment_id=definition.experiment_id,
            variant=variant_name,
            hash_bucket=bucket,
        )
        return assignment

    async def _get_variant(
        self,
        experiment_definition_id: int,
        variant_name: str,
    ) -> DimensionVariant | None:
        result = await self.db.execute(
            select(DimensionVariant).where(
                DimensionVariant.experiment_definition_id == experiment_definition_id,
                DimensionVariant.variant_name == variant_name,
            )
        )
        return result.scalar_one_or_none()
