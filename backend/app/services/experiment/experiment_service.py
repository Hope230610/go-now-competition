"""ExperimentService — A/B experiment assignment and variant resolution."""

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.experiment.experiment_config import ExperimentConfig
from app.repositories.experiment_config import ExperimentConfigRepository
from app.repositories.user_assignment import UserAssignmentRepository

logger = structlog.get_logger(__name__)

# Hash bucket range: 0-99
_HASH_MODULUS = 100


def compute_hash_bucket(user_id: int) -> int:
    """Deterministic hash bucket for user assignment.

    Uses multiply-shift (golden-ratio hashing) to distribute users into
    buckets 0-99. The same user always gets the same bucket (consistency
    guarantee). Multiplication by the golden-ratio constant ensures
    uniform distribution even for sequential integer IDs.
    """
    h = (user_id * 0x9E3779B9) & 0xFFFFFFFF
    return h % _HASH_MODULUS


def assign_variant_from_bucket(
    bucket: int,
    variants: list[dict],
) -> str:
    """Map a hash bucket to a variant name.

    Splits the 0-99 range evenly across variants.
    With 2 variants: bucket 0-49 → first, 50-99 → second.
    """
    if not variants:
        raise ValueError("No variants defined in experiment config")

    count = len(variants)
    index = min(bucket * count // _HASH_MODULUS, count - 1)
    return variants[index]["name"]


class ExperimentService:
    """Resolves experiment variant for a user.

    Usage in pipeline:
        service = ExperimentService(db)
        context = await service.resolve_for_session(user_id)
        # context is None if no active experiment, or:
        # {experiment_id, variant, memory_injected, memory_surface}
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self._config_repo = ExperimentConfigRepository(db)
        self._assignment_repo = UserAssignmentRepository(db)

    async def resolve_for_session(self, user_id: int) -> dict | None:
        """Resolve experiment context for a user session.

        Returns None if no active experiment exists.
        Otherwise returns experiment context dict with variant info.

        Behavior Control Layer v1: includes policy_override when the
        experiment variant defines one (for multi-policy experiments).
        """
        config = await self._config_repo.get_active_experiment()
        if config is None:
            return None

        # Get or create assignment
        assignment = await self._assignment_repo.get_assignment(
            user_id=user_id,
            experiment_config_id=config.id,
        )

        if assignment is None:
            assignment = await self._create_assignment(user_id, config)

        # Build context
        is_toneshift = assignment.variant == "ToneShift"
        context = {
            "experiment_id": config.experiment_id,
            "variant": assignment.variant,
            "memory_injected": is_toneshift,
            "memory_surface": "MotivationMessage",
        }

        # Behavior Control Layer v1: extract policy_override from variant config
        policy_override = None
        if config.variants:
            for variant_def in config.variants:
                if variant_def.get("name") == assignment.variant:
                    policy_override = variant_def.get("policy_override")
                    break
        if policy_override:
            context["policy_override"] = policy_override

        logger.info(
            "experiment.variant.resolved",
            user_id=user_id,
            experiment_id=config.experiment_id,
            variant=assignment.variant,
            memory_injected=is_toneshift,
            policy_override=policy_override,
        )

        return context

    async def _create_assignment(self, user_id: int, config: ExperimentConfig) -> "UserAssignment":
        """Create a new deterministic assignment for a user."""
        bucket = compute_hash_bucket(user_id)
        variant = assign_variant_from_bucket(bucket, config.variants)

        assignment = await self._assignment_repo.create_assignment(
            user_id=user_id,
            experiment_config_id=config.id,
            variant=variant,
            hash_bucket=bucket,
        )

        logger.info(
            "experiment.variant.assigned",
            user_id=user_id,
            experiment_id=config.experiment_id,
            variant=variant,
            hash_bucket=bucket,
        )

        return assignment

    async def get_active_experiment(self) -> ExperimentConfig | None:
        """Get the currently active experiment configuration."""
        return await self._config_repo.get_active_experiment()

    async def get_assignment_counts(self) -> dict:
        """Get variant assignment counts for the active experiment."""
        config = await self._config_repo.get_active_experiment()
        if config is None:
            return {"experiment": None, "counts": {}}

        counts = await self._assignment_repo.count_by_variant(config.id)
        return {
            "experiment": config.experiment_id,
            "variants": config.variants,
            "counts": counts,
            "min_sample_size": config.min_sample_size,
        }
