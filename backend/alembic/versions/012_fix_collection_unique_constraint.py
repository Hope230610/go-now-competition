"""Replace UniqueConstraint with partial unique index on user_collections.

The existing UniqueConstraint covers ALL rows including soft-deleted ones.
This causes an integrity error when re-saving a place after unsave, because
the soft-deleted row still occupies the unique key.

Fix: Drop the blanket UniqueConstraint and replace with a partial unique
index that only covers active rows (soft_deleted_at IS NULL).

Revision ID: 012_fix_collection_unique_constraint
Revises: 011_add_behavior_control_layer
Create Date: 2026-05-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "012_fix_collection_unique_constraint"
down_revision: Union[str, None] = "011_add_behavior_control_layer"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop the blanket unique constraint that includes soft-deleted rows
    op.drop_constraint(
        "uq_user_collections_user_place",
        "user_collections",
        type_="unique",
    )

    # Create a partial unique index that only enforces uniqueness for active rows.
    # This allows save → unsave → save (reactivating the soft-deleted row).
    op.create_index(
        "uq_user_collections_active_user_place",
        "user_collections",
        ["user_id", "place_id"],
        unique=True,
        postgresql_where="soft_deleted_at IS NULL",
    )


def downgrade() -> None:
    op.drop_index(
        "uq_user_collections_active_user_place",
        table_name="user_collections",
    )
    op.create_unique_constraint(
        "uq_user_collections_user_place",
        "user_collections",
        ["user_id", "place_id"],
    )
