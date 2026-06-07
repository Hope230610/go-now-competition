"""Seed script for the Motivation Message Tone Shift A/B experiment.

Usage:
    cd backend && python -m app.scripts.seed_experiment

Creates the initial experiment config (exp_tone_shift_001) with:
- Control variant: no memory injection, neutral tone
- ToneShift variant: memory injected, tone shifted
- 4-week duration from now
"""

import asyncio
from datetime import datetime, timedelta, timezone

from app.db import AsyncSessionLocal
from app.repositories.experiment_config import ExperimentConfigRepository


EXPERIMENT_ID = "exp_tone_shift_001"
EXPERIMENT_NAME = "Motivation Message Tone Shift"
HYPOTHESIS = (
    "Tone-shifted motivation messages increase user action, "
    "engagement, and perceived being remembered."
)
VARIANTS = [
    {"name": "Control", "description": "Neutral tone, no memory injection"},
    {"name": "ToneShift", "description": "Motivation message tone shifted to reference prior behavior subtly"},
]
MIN_SAMPLE_SIZE = 20
DURATION_WEEKS = 4


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        repo = ExperimentConfigRepository(db)

        existing = await repo.get_by_experiment_id(EXPERIMENT_ID)
        if existing:
            print(f"Experiment '{EXPERIMENT_ID}' already exists (id={existing.id}, active={existing.is_active})")
            return

        now = datetime.now(timezone.utc)
        end = now + timedelta(weeks=DURATION_WEEKS)

        config = await repo.create_experiment(
            experiment_id=EXPERIMENT_ID,
            name=EXPERIMENT_NAME,
            hypothesis=HYPOTHESIS,
            start_date=now,
            end_date=end,
            variants=VARIANTS,
            min_sample_size=MIN_SAMPLE_SIZE,
            is_active=True,
        )

        await db.commit()
        print(f"Created experiment '{EXPERIMENT_ID}' (id={config.id})")
        print(f"  Variants: {[v['name'] for v in VARIANTS]}")
        print(f"  Duration: {now.date()} → {end.date()}")
        print(f"  Min sample size: {MIN_SAMPLE_SIZE} per variant")


if __name__ == "__main__":
    asyncio.run(seed())
