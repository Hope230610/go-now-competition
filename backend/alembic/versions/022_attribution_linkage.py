"""Add attribution_record_id FK to outcome_evaluation_records.

Revision ID: 022_attribution_linkage
Revises: 021_experiment_runtime_v1
Create Date: 2026-05-26
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "022_attribution_linkage"
down_revision: Union[str, None] = "021_experiment_runtime_v1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "outcome_evaluation_records",
        sa.Column(
            "attribution_record_id",
            sa.BigInteger,
            sa.ForeignKey("attribution_records.id", ondelete="SET NULL"),
            nullable=True,
            comment="FK to attribution record (Behavioral Experiment Runtime v1)",
        ),
    )
    op.create_index(
        "idx_oer_attribution",
        "outcome_evaluation_records",
        ["attribution_record_id"],
    )


def downgrade() -> None:
    op.drop_index("idx_oer_attribution", table_name="outcome_evaluation_records")
    op.drop_column("outcome_evaluation_records", "attribution_record_id")
