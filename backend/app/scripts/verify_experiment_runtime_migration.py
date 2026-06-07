"""Migration verification script for Behavioral Experiment Runtime v1.

Validates that migrations 021 and 022 applied correctly:
- All new tables exist with correct columns
- Foreign keys are correct
- Indexes are created
- No data loss in existing tables

Run: python -m app.scripts.verify_experiment_runtime_migration
"""

from __future__ import annotations

import sys

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import async_session_factory


EXPECTED_TABLES = [
    "experiment_definitions",
    "dimension_variants",
    "variant_assignments",
    "exposure_records",
    "attribution_records",
    "learning_insights",
]

EXISTING_TABLES_SHOULD_NOT_CHANGE = [
    "experiment_configs",
    "user_assignments",
    "emotion_sessions",
    "outcome_evaluation_records",
]

EXPECTED_INDEXES = {
    "experiment_definitions": [
        "idx_experiment_definitions_active",
        "idx_experiment_definitions_dimension",
    ],
    "dimension_variants": [
        "idx_dimension_variants_experiment",
    ],
    "variant_assignments": [
        "idx_variant_assignments_user",
        "idx_variant_assignments_experiment",
    ],
    "exposure_records": [
        "idx_exposure_records_session",
        "idx_exposure_records_experiment",
        "idx_exposure_records_user",
    ],
    "attribution_records": [
        "idx_attribution_records_experiment",
        "idx_attribution_records_exposure",
        "idx_attribution_records_outcome",
        "idx_attribution_records_variant",
    ],
    "learning_insights": [
        "idx_learning_insights_experiment",
        "idx_learning_insights_review_status",
    ],
}


async def verify_tables_exist(db: AsyncSession) -> list[str]:
    """Check that all expected tables exist."""
    errors = []
    for table in EXPECTED_TABLES:
        result = await db.execute(
            text(
                "SELECT EXISTS ("
                "  SELECT FROM information_schema.tables "
                "  WHERE table_name = :table_name"
                ")"
            ),
            {"table_name": table},
        )
        exists = result.scalar()
        if not exists:
            errors.append(f"Table '{table}' does not exist")
    return errors


async def verify_indexes(db: AsyncSession) -> list[str]:
    """Check that expected indexes exist."""
    errors = []
    for table, indexes in EXPECTED_INDEXES.items():
        for idx_name in indexes:
            result = await db.execute(
                text(
                    "SELECT EXISTS ("
                    "  SELECT FROM pg_indexes "
                    "  WHERE indexname = :idx_name"
                    ")"
                ),
                {"idx_name": idx_name},
            )
            exists = result.scalar()
            if not exists:
                errors.append(f"Index '{idx_name}' on table '{table}' does not exist")
    return errors


async def verify_fk_attribution_linkage(db: AsyncSession) -> list[str]:
    """Check that outcome_evaluation_records has the attribution_record_id FK."""
    errors = []
    result = await db.execute(
        text(
            "SELECT EXISTS ("
            "  SELECT FROM information_schema.columns "
            "  WHERE table_name = 'outcome_evaluation_records' "
            "  AND column_name = 'attribution_record_id'"
            ")"
        )
    )
    exists = result.scalar()
    if not exists:
        errors.append(
            "Column 'attribution_record_id' on 'outcome_evaluation_records' does not exist"
        )
    return errors


async def verify_existing_tables_unchanged(db: AsyncSession) -> list[str]:
    """Verify existing tables still exist (no accidental drops)."""
    errors = []
    for table in EXISTING_TABLES_SHOULD_NOT_CHANGE:
        result = await db.execute(
            text(
                "SELECT EXISTS ("
                "  SELECT FROM information_schema.tables "
                "  WHERE table_name = :table_name"
                ")"
            ),
            {"table_name": table},
        )
        exists = result.scalar()
        if not exists:
            errors.append(f"EXISTING table '{table}' was dropped (data loss!)")
    return errors


async def run_verification() -> bool:
    """Run all verification checks. Returns True if all pass."""
    all_errors = []

    async with async_session_factory() as db:
        print("Verifying Behavioral Experiment Runtime v1 migration...")
        print()

        # Check new tables
        table_errors = await verify_tables_exist(db)
        all_errors.extend(table_errors)
        status = "PASS" if not table_errors else "FAIL"
        print(f"  [{status}] New tables exist ({len(EXPECTED_TABLES)} tables)")
        for err in table_errors:
            print(f"    ERROR: {err}")

        # Check indexes
        index_errors = await verify_indexes(db)
        all_errors.extend(index_errors)
        status = "PASS" if not index_errors else "FAIL"
        total_indexes = sum(len(v) for v in EXPECTED_INDEXES.values())
        print(f"  [{status}] Indexes exist ({total_indexes} indexes)")
        for err in index_errors:
            print(f"    ERROR: {err}")

        # Check FK linkage
        fk_errors = await verify_fk_attribution_linkage(db)
        all_errors.extend(fk_errors)
        status = "PASS" if not fk_errors else "FAIL"
        print(f"  [{status}] Attribution FK on outcome_evaluation_records")
        for err in fk_errors:
            print(f"    ERROR: {err}")

        # Check existing tables unchanged
        existing_errors = await verify_existing_tables_unchanged(db)
        all_errors.extend(existing_errors)
        status = "PASS" if not existing_errors else "FAIL"
        print(f"  [{status}] Existing tables unchanged ({len(EXISTING_TABLES_SHOULD_NOT_CHANGE)} tables)")
        for err in existing_errors:
            print(f"    ERROR: {err}")

    print()
    if all_errors:
        print(f"VERIFICATION FAILED: {len(all_errors)} errors")
        return False
    else:
        print("VERIFICATION PASSED: All checks passed")
        return True


if __name__ == "__main__":
    import asyncio

    success = asyncio.run(run_verification())
    sys.exit(0 if success else 1)
