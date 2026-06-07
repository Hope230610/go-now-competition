"""019: Runtime enforcement infrastructure.

- PostgreSQL trigger on governance_audit_log (append-only defense)
- runtime_capability_state table (persisted capability permissions per-user)
- shadow_policy_log table (append-only record of blocked adaptations)

Revision ID: 019
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "019"
down_revision = "018"
branch_labels = None
depends_on = None

# PostgreSQL function that blocks UPDATE/DELETE on governance_audit_log
# Respects app.governance_archival session variable for authorized administrative deletes
AUDIT_IMMUTABILITY_TRIGGER_SQL = """
CREATE OR REPLACE FUNCTION block_audit_mutation()
RETURNS TRIGGER AS $$
BEGIN
    IF current_setting('app.governance_archival', true) = 'true' THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'ImmutableRecordError: % blocked on governance_audit_log. This record is append-only.',
        TG_OP;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
"""

AUDIT_TRIGGER_ATTACH_SQL = """
CREATE TRIGGER trg_governance_audit_immutable
    BEFORE UPDATE OR DELETE ON governance_audit_log
    FOR EACH ROW
    EXECUTE FUNCTION block_audit_mutation();
"""

AUDIT_TRIGGER_DETACH_SQL = """
DROP TRIGGER IF EXISTS trg_governance_audit_immutable ON governance_audit_log;
"""

AUDIT_FUNCTION_DETACH_SQL = """
DROP FUNCTION IF EXISTS block_audit_mutation();
"""


def upgrade() -> None:
    # --- PostgreSQL trigger: governance_audit_log immutability ---
    op.execute(AUDIT_IMMUTABILITY_TRIGGER_SQL)
    op.execute(AUDIT_TRIGGER_ATTACH_SQL)

    # --- runtime_capability_state: persisted capability permissions per-user ---
    op.create_table(
        "runtime_capability_state",
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
            comment="User this capability state belongs to",
        ),
        sa.Column(
            "capabilities",
            postgresql.JSONB(),
            nullable=False,
            server_default="{}",
            comment="CapabilityPermissions as JSONB: {le, write_policy, personalize, experiment, memory_mutation}",
        ),
        sa.Column(
            "runtime_state",
            sa.String(20),
            nullable=False,
            server_default="ACTIVE",
            comment="RuntimeState: ACTIVE | DEGRADED | SHADOW | FREEZE | RECOVERING | REVALIDATING",
        ),
        sa.Column(
            "risk_snapshot",
            postgresql.JSONB(),
            nullable=True,
            comment="RiskProfile at time of last governance evaluation",
        ),
        sa.Column(
            "proposed_runtime",
            postgresql.JSONB(),
            nullable=True,
            comment="Proposed adaptations not yet promoted to active",
        ),
        sa.Column(
            "active_runtime",
            postgresql.JSONB(),
            nullable=True,
            comment="Currently active adaptations (scoring weights, policy params)",
        ),
        sa.Column(
            "last_active_snapshot",
            postgresql.JSONB(),
            nullable=True,
            comment="Snapshot of active_runtime before FREEZE for rollback/recovery",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "valid_until",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Capabilities expire after this timestamp (default: updated_at + 24h)",
        ),
        sa.Column(
            "recovery_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when RECOVERING state began (for ramp-up timing)",
        ),
        sa.Column(
            "last_governance_evaluation_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp of last governance pipeline evaluation",
        ),
        comment="Persisted runtime capability state per-user — P3-C enforcement",
    )
    op.create_index(
        "idx_rcs_valid_until",
        "runtime_capability_state",
        ["valid_until"],
    )

    # --- shadow_policy_log: append-only record of blocked adaptations ---
    op.create_table(
        "shadow_policy_log",
        sa.Column(
            "id",
            sa.BigInteger,
            primary_key=True,
            autoincrement=True,
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "signal_key",
            sa.String(100),
            nullable=False,
            comment="Preference signal key that was blocked",
        ),
        sa.Column(
            "proposed_value",
            sa.Float,
            nullable=True,
            comment="Value the system wanted to write",
        ),
        sa.Column(
            "proposed_confidence",
            sa.Float,
            nullable=True,
            comment="Confidence of the proposed value",
        ),
        sa.Column(
            "blocked_by",
            sa.String(50),
            nullable=False,
            comment="Capability that prevented promotion",
        ),
        sa.Column(
            "risk_snapshot",
            postgresql.JSONB(),
            nullable=True,
            comment="RiskProfile at time of blocked write",
        ),
        sa.Column(
            "runtime_state",
            sa.String(20),
            nullable=False,
            comment="RuntimeState at time of blocked write",
        ),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        comment="Append-only shadow adaptation log — P3-C",
    )
    op.create_index("idx_spl_user_id", "shadow_policy_log", ["user_id"])
    op.create_index("idx_spl_signal_key", "shadow_policy_log", ["signal_key"])
    op.create_index("idx_spl_timestamp", "shadow_policy_log", ["timestamp"])

    # Attach immutability trigger to shadow_policy_log as well
    op.execute("""
        CREATE OR REPLACE FUNCTION block_shadow_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            IF current_setting('app.governance_archival', true) = 'true' THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'ImmutableRecordError: % blocked on shadow_policy_log. This record is append-only.',
                TG_OP;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER trg_shadow_policy_log_immutable
            BEFORE UPDATE OR DELETE ON shadow_policy_log
            FOR EACH ROW
            EXECUTE FUNCTION block_shadow_mutation();
    """)


def downgrade() -> None:
    # Detach triggers
    op.execute(AUDIT_TRIGGER_DETACH_SQL)
    op.execute(AUDIT_FUNCTION_DETACH_SQL)
    op.execute("""
        DROP TRIGGER IF EXISTS trg_shadow_policy_log_immutable ON shadow_policy_log;
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS block_shadow_mutation();
    """)

    op.drop_index("idx_spl_timestamp", "shadow_policy_log")
    op.drop_index("idx_spl_signal_key", "shadow_policy_log")
    op.drop_index("idx_spl_user_id", "shadow_policy_log")
    op.drop_table("shadow_policy_log")

    op.drop_index("idx_rcs_valid_until", "runtime_capability_state")
    op.drop_table("runtime_capability_state")
