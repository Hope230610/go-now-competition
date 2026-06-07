"""020: Extend LongitudinalPreferenceState with proposed fields.

Adds proposed_value, proposed_confidence, proposed_at for shadow
adaptation proposed vs active separation.

Revision ID: 020
"""

from alembic import op
import sqlalchemy as sa

revision = "020"
down_revision = "019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "longitudinal_preference_states",
        sa.Column(
            "proposed_value",
            sa.Float,
            nullable=True,
            comment="Proposed value when WRITE_POLICY=False (shadow adaptation)",
        ),
    )
    op.add_column(
        "longitudinal_preference_states",
        sa.Column(
            "proposed_confidence",
            sa.Float,
            nullable=True,
            comment="Proposed confidence when WRITE_POLICY=False",
        ),
    )
    op.add_column(
        "longitudinal_preference_states",
        sa.Column(
            "proposed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when proposed value was computed",
        ),
    )


def downgrade() -> None:
    op.drop_column("longitudinal_preference_states", "proposed_at")
    op.drop_column("longitudinal_preference_states", "proposed_confidence")
    op.drop_column("longitudinal_preference_states", "proposed_value")
