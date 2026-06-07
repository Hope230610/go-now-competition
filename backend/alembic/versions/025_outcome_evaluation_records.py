"""Create outcome_evaluation_records table.

Revision ID: 025_outcome_evaluation_records
Revises: 024_action_session_reconnect
Create Date: 2026-05-27
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "025_outcome_evaluation_records"
down_revision: Union[str, None] = "024_action_session_reconnect"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "action_outcome_records",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "action_session_id",
            sa.BigInteger,
            sa.ForeignKey("action_sessions.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to originating action session",
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to users (denormalized for query efficiency)",
        ),
        sa.Column(
            "completion_level",
            sa.SmallInteger(),
            nullable=False,
            server_default="0",
            comment="0=no_action, 1=departed, 2=arrived, 3=reflected",
        ),
        sa.Column(
            "reflection_score",
            sa.Float(),
            nullable=True,
            comment="Self-report score from reflection (nullable if no reflection)",
        ),
        sa.Column(
            "emotion_delta",
            sa.Float(),
            nullable=True,
            comment="Valence change from recommendation time to follow-up session",
        ),
        sa.Column(
            "intervention_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Total interventions delivered during this action session",
        ),
        sa.Column(
            "reentry_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Number of re-entry events for this session",
        ),
        sa.Column(
            "evaluation_time",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            comment="When this evaluation was created",
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default="1.0",
            comment="Evaluation confidence (1.0=high, 0.0=skip)",
        ),
        sa.Column(
            "metadata_",
            JSONB,
            nullable=True,
            comment="Flexible evaluation metadata",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("public_id", name="uq_outcome_eval_public_id"),
        comment="Behavioral outcome evaluation records per action session",
    )

    op.create_index(
        "idx_action_outcome_user",
        "action_outcome_records",
        ["user_id", "evaluation_time"],
    )
    op.create_index(
        "idx_action_outcome_session",
        "action_outcome_records",
        ["action_session_id"],
    )


def downgrade() -> None:
    op.drop_index("idx_action_outcome_session", table_name="action_outcome_records")
    op.drop_index("idx_action_outcome_user", table_name="action_outcome_records")
    op.drop_table("action_outcome_records")