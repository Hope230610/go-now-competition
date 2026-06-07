"""Initial schema — all P0 entities.

Creates the complete database schema for Go Now:
- 4 PostgreSQL ENUM types
- 11 tables (users, emotion_sessions, emotion_snapshots, emotion_analyses,
  scenarios, recommendations, recommendation_items, explainability_records,
  motivation_messages, ai_reasoning_traces, interaction_logs)

Revision ID: 001_initial
Revises:
Create Date: 2026-05-11
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# ---------------------------------------------------------------------------
# ENUM type definitions (created before any table that references them)
# ---------------------------------------------------------------------------
_session_status_enum = postgresql.ENUM(
    "created",
    "analyzing",
    "reasoning",
    "generating",
    "completed",
    "failed",
    name="session_status",
    create_type=False,
)

_input_method_enum = postgresql.ENUM(
    "text",
    "voice",
    "emoji",
    name="input_method",
    create_type=False,
)

_recommendation_status_enum = postgresql.ENUM(
    "generated",
    "delivered",
    "viewed",
    "acted_on",
    "expired",
    "failed",
    name="recommendation_status",
    create_type=False,
)

_feedback_status_enum = postgresql.ENUM(
    "pending",
    "submitted",
    "expired",
    name="feedback_status",
    create_type=False,
)


def upgrade() -> None:
    # ===================================================================
    # STEP 1: Create PostgreSQL ENUM types
    # ===================================================================
    _session_status_enum.create(op.get_bind(), checkfirst=True)
    _input_method_enum.create(op.get_bind(), checkfirst=True)
    _recommendation_status_enum.create(op.get_bind(), checkfirst=True)
    _feedback_status_enum.create(op.get_bind(), checkfirst=True)

    # ===================================================================
    # STEP 2: Create tables (dependency order)
    # ===================================================================

    # --- 2.1 users ---
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "email",
            sa.String(255),
            nullable=True,
            comment="User email (nullable for third-party auth users)",
        ),
        sa.Column(
            "phone",
            sa.String(20),
            nullable=True,
            comment="User phone number",
        ),
        sa.Column(
            "nickname",
            sa.String(100),
            nullable=True,
            comment="User display name",
        ),
        sa.Column("avatar_url", sa.Text, nullable=True, comment="Avatar URL"),
        sa.Column(
            "is_active",
            sa.Boolean,
            nullable=False,
            server_default="true",
            comment="Account active status",
        ),
        sa.Column(
            "last_login_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Last login timestamp",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Soft delete timestamp; NULL means active",
        ),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("public_id", name="uq_users_public_id"),
        comment="System users — the anchor entity for all data",
    )

    # --- 2.2 emotion_sessions ---
    op.create_table(
        "emotion_sessions",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "trace_id",
            sa.String(36),
            nullable=False,
            comment="Unique request-level trace identifier",
        ),
        sa.Column(
            "correlation_id",
            sa.String(36),
            nullable=True,
            comment="Cross-service correlation identifier",
        ),
        sa.Column(
            "request_id",
            sa.String(36),
            nullable=True,
            comment="HTTP request identifier",
        ),
        sa.Column(
            "source",
            sa.String(50),
            nullable=False,
            server_default="api",
            comment="Request origin: api / webhook / cron",
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
            comment="Owner user ID",
        ),
        sa.Column(
            "status",
            _session_status_enum,
            nullable=False,
            server_default="created",
            comment="Session lifecycle state",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            comment="Session creation timestamp",
        ),
        sa.Column(
            "analyzed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when emotion analysis completed",
        ),
        sa.Column(
            "reasoned_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when scenario reasoning completed",
        ),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when recommendation generation completed",
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when session completed or failed",
        ),
        sa.Column(
            "error_message",
            sa.String(500),
            nullable=True,
            comment="Error message if session failed",
        ),
        sa.UniqueConstraint("public_id", name="uq_emotion_sessions_public_id"),
        comment="Core transaction entity — one complete emotion-to-recommendation cycle",
    )

    # --- 2.3 emotion_snapshots ---
    op.create_table(
        "emotion_snapshots",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "session_id",
            sa.BigInteger,
            sa.ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
            comment="Parent session ID (1:1 with session)",
        ),
        sa.Column(
            "raw_input",
            postgresql.JSONB,
            nullable=False,
            comment="Original user input (text/voice_transcript/emoji_combination)",
        ),
        sa.Column(
            "input_method",
            _input_method_enum,
            nullable=False,
            comment="Input modality: text / voice / emoji",
        ),
        sa.Column(
            "language",
            sa.String(10),
            nullable=True,
            comment="Detected or specified language code (e.g. zh-CN)",
        ),
        sa.Column(
            "captured_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            comment="Precise timestamp of user input capture",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("public_id", name="uq_emotion_snapshots_public_id"),
        comment="Immutable snapshot of user's raw emotion input",
    )

    # --- 2.4 emotion_analyses ---
    op.create_table(
        "emotion_analyses",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "session_id",
            sa.BigInteger,
            sa.ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
            comment="Parent session ID (1:1 with session)",
        ),
        sa.Column(
            "primary_emotion",
            sa.String(50),
            nullable=False,
            comment="Primary emotion label (e.g. lonely, anxious, bored)",
        ),
        sa.Column(
            "primary_emotion_label",
            sa.String(100),
            nullable=False,
            comment="Human-readable primary emotion name",
        ),
        sa.Column(
            "secondary_emotion",
            sa.String(50),
            nullable=True,
            comment="Secondary emotion label (nullable if single emotion detected)",
        ),
        sa.Column(
            "secondary_emotion_label",
            sa.String(100),
            nullable=True,
            comment="Human-readable secondary emotion name",
        ),
        sa.Column(
            "intensity",
            sa.Float,
            nullable=False,
            comment="Emotion intensity score [0.0, 1.0]",
        ),
        sa.Column(
            "valence",
            sa.Float,
            nullable=True,
            comment="Valence score [-1.0, 1.0] (negative=unpleasant, positive=pleasant)",
        ),
        sa.Column(
            "arousal",
            sa.Float,
            nullable=True,
            comment="Arousal score [0.0, 1.0] (low=calm, high=excited)",
        ),
        sa.Column(
            "analysis_result",
            postgresql.JSONB,
            nullable=False,
            comment="Full structured analysis output (schema-versioned)",
        ),
        sa.Column(
            "potential_needs",
            postgresql.JSONB,
            nullable=True,
            comment="AI-inferred potential user needs",
        ),
        sa.Column(
            "confidence",
            sa.Float,
            nullable=False,
            comment="Overall analysis confidence [0.0, 1.0]",
        ),
        sa.Column(
            "prompt_version_id",
            sa.BigInteger,
            nullable=True,
            comment="ID of the PromptVersion used for analysis (FK added in P2)",
        ),
        sa.Column(
            "rule_match_source",
            sa.String(50),
            nullable=True,
            comment="Rule engine match source: rule_based / hybrid / ai_only",
        ),
        sa.Column(
            "model_version",
            sa.String(50),
            nullable=True,
            comment="AI model version used for analysis",
        ),
        sa.Column(
            "latency_ms",
            sa.BigInteger,
            nullable=True,
            comment="AI analysis latency in milliseconds",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("public_id", name="uq_emotion_analyses_public_id"),
        comment="Immutable AI emotion analysis result per session",
    )

    # --- 2.5 scenarios ---
    op.create_table(
        "scenarios",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "session_id",
            sa.BigInteger,
            sa.ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
            comment="Parent session ID (1:1 with session)",
        ),
        sa.Column(
            "scenario_type",
            sa.String(50),
            nullable=False,
            comment="Classified scenario type (e.g. solo_evening, rainy_afternoon)",
        ),
        sa.Column(
            "scenario_context",
            postgresql.JSONB,
            nullable=False,
            comment="Composite context: time_of_day, weather, location_type, etc.",
        ),
        sa.Column(
            "matched_rules",
            postgresql.JSONB,
            nullable=True,
            comment="Matched ScenarioRule IDs and codes",
        ),
        sa.Column(
            "recommendation_strategy",
            sa.String(50),
            nullable=False,
            comment="Selected recommendation strategy based on matched rules",
        ),
        sa.Column(
            "strategy_reasoning",
            sa.String(500),
            nullable=True,
            comment="Human-readable explanation of why this strategy was selected",
        ),
        sa.Column(
            "context_confidence",
            sa.Float,
            nullable=True,
            comment="Confidence in scenario classification [0.0, 1.0]",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("public_id", name="uq_scenarios_public_id"),
        comment="Immutable scenario context snapshot for a recommendation",
    )

    # --- 2.6 recommendations ---
    op.create_table(
        "recommendations",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "session_id",
            sa.BigInteger,
            sa.ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
            comment="Parent session ID (1:1 with session)",
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            comment="Owner user ID (denormalized for query performance)",
        ),
        sa.Column(
            "status",
            _recommendation_status_enum,
            nullable=False,
            server_default="generated",
            comment="Recommendation lifecycle state",
        ),
        sa.Column(
            "feedback_status",
            _feedback_status_enum,
            nullable=False,
            server_default="pending",
            comment="Feedback collection state",
        ),
        sa.Column(
            "strategy_used",
            sa.String(50),
            nullable=False,
            comment="Recommendation strategy applied (e.g. emotional_match, scenario_fit)",
        ),
        sa.Column(
            "total_items",
            sa.BigInteger,
            nullable=False,
            comment="Number of recommendation items generated",
        ),
        sa.Column(
            "delivered_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when recommendation was delivered to user",
        ),
        sa.Column(
            "viewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when user viewed the recommendation",
        ),
        sa.Column(
            "acted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when user acted on the recommendation",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.UniqueConstraint("public_id", name="uq_recommendations_public_id"),
        comment="Complete recommendation result per session",
    )

    # --- 2.7 recommendation_items ---
    op.create_table(
        "recommendation_items",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "recommendation_id",
            sa.BigInteger,
            sa.ForeignKey("recommendations.id", ondelete="CASCADE"),
            nullable=False,
            comment="Parent recommendation ID",
        ),
        sa.Column(
            "place_id",
            sa.BigInteger,
            nullable=False,
            comment="Recommended place ID (FK to places table, added in P2)",
        ),
        sa.Column(
            "ranking_position",
            sa.Integer,
            nullable=False,
            comment="Position in recommendation list (1-indexed)",
        ),
        sa.Column(
            "reason",
            sa.Text,
            nullable=False,
            comment="AI-generated reason for this recommendation",
        ),
        sa.Column(
            "emotion_match_score",
            sa.Float,
            nullable=False,
            comment="How well this place matches the user's emotion [0.0, 1.0]",
        ),
        sa.Column(
            "scenario_fit_score",
            sa.Float,
            nullable=False,
            comment="How well this place fits the current scenario [0.0, 1.0]",
        ),
        sa.Column(
            "confidence",
            sa.Float,
            nullable=False,
            comment="Overall confidence in this recommendation [0.0, 1.0]",
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB,
            nullable=True,
            comment="Additional scoring and ranking metadata",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("public_id", name="uq_recommendation_items_public_id"),
        comment="Single place recommendation within a Recommendation",
    )

    # --- 2.8 explainability_records ---
    op.create_table(
        "explainability_records",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "recommendation_item_id",
            sa.BigInteger,
            sa.ForeignKey("recommendation_items.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
            comment="Parent recommendation item ID (1:1 with item)",
        ),
        sa.Column(
            "emotion_reasoning",
            sa.Text,
            nullable=False,
            comment="Why this place matches the user's detected emotion",
        ),
        sa.Column(
            "scenario_reasoning",
            sa.Text,
            nullable=True,
            comment="Why this place fits the current scenario context",
        ),
        sa.Column(
            "emotion_match_detail",
            postgresql.JSONB,
            nullable=False,
            comment="Structured detail of emotion-to-place matching",
        ),
        sa.Column(
            "scenario_match_detail",
            postgresql.JSONB,
            nullable=True,
            comment="Structured detail of scenario-to-place matching",
        ),
        sa.Column(
            "distance_factor",
            sa.Float,
            nullable=True,
            comment="Distance adjustment factor [0.0, 1.0] (1.0 = closest)",
        ),
        sa.Column(
            "historical_reference",
            sa.Text,
            nullable=True,
            comment="Reference to user's historical preferences (if any)",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("public_id", name="uq_explainability_records_public_id"),
        comment="Immutable explainability record for a recommendation item",
    )

    # --- 2.9 motivation_messages ---
    op.create_table(
        "motivation_messages",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "recommendation_id",
            sa.BigInteger,
            sa.ForeignKey("recommendations.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
            comment="Parent recommendation ID (1:1 with recommendation)",
        ),
        sa.Column(
            "message_text",
            sa.Text,
            nullable=False,
            comment="The generated motivation message content",
        ),
        sa.Column(
            "style",
            sa.String(50),
            nullable=False,
            comment="Message style: gentle / data_driven / activity_suggestion / companion",
        ),
        sa.Column(
            "prompt_version_id",
            sa.BigInteger,
            nullable=True,
            comment="PromptVersion used to generate this message (FK added in P2)",
        ),
        sa.Column(
            "latency_ms",
            sa.BigInteger,
            nullable=True,
            comment="LLM generation latency in milliseconds",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("public_id", name="uq_motivation_messages_public_id"),
        comment="Immutable AI-generated motivation message per recommendation",
    )

    # --- 2.10 ai_reasoning_traces ---
    op.create_table(
        "ai_reasoning_traces",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "trace_id",
            sa.String(36),
            nullable=False,
            comment="Unique request-level trace identifier",
        ),
        sa.Column(
            "correlation_id",
            sa.String(36),
            nullable=True,
            comment="Cross-service correlation identifier",
        ),
        sa.Column(
            "request_id",
            sa.String(36),
            nullable=True,
            comment="HTTP request identifier",
        ),
        sa.Column(
            "source",
            sa.String(50),
            nullable=False,
            server_default="api",
            comment="Request origin: api / webhook / cron",
        ),
        sa.Column(
            "session_id",
            sa.BigInteger,
            sa.ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
            nullable=False,
            comment="Parent session ID",
        ),
        sa.Column(
            "span_id",
            sa.String(36),
            nullable=True,
            comment="Sub-step identifier within the reasoning chain",
        ),
        sa.Column(
            "step_type",
            sa.String(50),
            nullable=False,
            comment="Reasoning step type: emotion_analysis / scenario_reasoning / "
            "recommendation_generation / motivation_generation",
        ),
        sa.Column(
            "prompt_version_id",
            sa.BigInteger,
            nullable=True,
            comment="PromptVersion used (FK added in P2)",
        ),
        sa.Column(
            "input_payload",
            postgresql.JSONB,
            nullable=False,
            comment="Complete input snapshot for exact reproducibility",
        ),
        sa.Column(
            "output_payload",
            postgresql.JSONB,
            nullable=False,
            comment="Complete output snapshot (raw LLM response + parsed results)",
        ),
        sa.Column(
            "model_name",
            sa.String(100),
            nullable=True,
            comment="AI model identifier (e.g. gemini-2.0-flash)",
        ),
        sa.Column(
            "model_version",
            sa.String(50),
            nullable=True,
            comment="Model version string",
        ),
        sa.Column(
            "latency_ms",
            sa.Integer,
            nullable=False,
            comment="Total latency for this reasoning step in milliseconds",
        ),
        sa.Column(
            "token_usage_prompt",
            sa.Integer,
            nullable=True,
            comment="Prompt tokens consumed",
        ),
        sa.Column(
            "token_usage_completion",
            sa.Integer,
            nullable=True,
            comment="Completion tokens consumed",
        ),
        sa.Column(
            "token_usage_total",
            sa.Integer,
            nullable=True,
            comment="Total tokens consumed",
        ),
        sa.Column(
            "finish_reason",
            sa.String(50),
            nullable=True,
            comment="LLM finish reason: stop / max_tokens / safety / error",
        ),
        sa.Column(
            "is_success",
            sa.Boolean,
            nullable=False,
            server_default="true",
            comment="Whether this reasoning step completed successfully",
        ),
        sa.Column(
            "error_detail",
            sa.String(1000),
            nullable=True,
            comment="Error details if step failed",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "public_id", name="uq_ai_reasoning_traces_public_id"
        ),
        comment="Immutable append-only AI reasoning trace for full auditability",
    )

    # --- 2.11 interaction_logs ---
    op.create_table(
        "interaction_logs",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Public-facing UUID for API and external references",
        ),
        sa.Column(
            "session_id",
            sa.BigInteger,
            sa.ForeignKey("emotion_sessions.id", ondelete="SET NULL"),
            nullable=True,
            comment="Related session ID (nullable for system-level events)",
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
            comment="Related user ID (nullable for system-level events)",
        ),
        sa.Column(
            "trace_id",
            sa.String(36),
            nullable=True,
            comment="Trace ID linking this event to a specific request chain",
        ),
        sa.Column(
            "event_type",
            sa.String(100),
            nullable=False,
            comment="Event type following namespace convention",
        ),
        sa.Column(
            "event_data",
            postgresql.JSONB,
            nullable=True,
            comment="Flexible event payload varying by event_type",
        ),
        sa.Column(
            "severity",
            sa.String(20),
            nullable=False,
            server_default="info",
            comment="Event severity: debug / info / warn / error",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("public_id", name="uq_interaction_logs_public_id"),
        comment="Append-only system event log for full observability",
    )

    # ===================================================================
    # STEP 3: Create indexes
    # ===================================================================

    # --- users ---
    op.create_index("idx_users_phone", "users", ["phone"])
    op.create_index(
        "idx_users_active_email",
        "users",
        ["email"],
        postgresql_where="deleted_at IS NULL",
    )
    op.create_index(
        "idx_users_active",
        "users",
        ["id"],
        postgresql_where="deleted_at IS NULL",
    )

    # --- emotion_sessions ---
    op.create_index(
        "idx_emotion_sessions_user_created",
        "emotion_sessions",
        ["user_id", sa.text("started_at DESC")],
    )
    op.create_index(
        "idx_emotion_sessions_active",
        "emotion_sessions",
        ["started_at"],
        postgresql_where="status NOT IN ('completed', 'failed')",
    )
    op.create_index(
        "idx_emotion_sessions_trace_id",
        "emotion_sessions",
        ["trace_id"],
    )

    # --- emotion_snapshots ---
    op.create_index(
        "idx_emotion_snapshots_session",
        "emotion_snapshots",
        ["session_id"],
    )

    # --- emotion_analyses ---
    op.create_index(
        "idx_emotion_analyses_session",
        "emotion_analyses",
        ["session_id"],
    )
    op.create_index(
        "idx_emotion_analyses_primary_emotion",
        "emotion_analyses",
        ["primary_emotion"],
    )

    # --- scenarios ---
    op.create_index(
        "idx_scenarios_session",
        "scenarios",
        ["session_id"],
    )

    # --- recommendations ---
    op.create_index(
        "idx_recommendations_user_created",
        "recommendations",
        ["user_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "idx_recommendations_session",
        "recommendations",
        ["session_id"],
    )
    op.create_index(
        "idx_recommendations_pending_feedback",
        "recommendations",
        ["created_at"],
        postgresql_where="feedback_status = 'pending'",
    )

    # --- recommendation_items ---
    op.create_index(
        "idx_recommendation_items_recommendation",
        "recommendation_items",
        ["recommendation_id"],
    )
    op.create_index(
        "idx_recommendation_items_place",
        "recommendation_items",
        ["place_id"],
    )

    # --- explainability_records ---
    op.create_index(
        "idx_explainability_records_item",
        "explainability_records",
        ["recommendation_item_id"],
    )

    # --- motivation_messages ---
    op.create_index(
        "idx_motivation_messages_recommendation",
        "motivation_messages",
        ["recommendation_id"],
    )

    # --- ai_reasoning_traces ---
    op.create_index(
        "idx_ai_reasoning_traces_session",
        "ai_reasoning_traces",
        ["session_id"],
    )
    op.create_index(
        "idx_ai_reasoning_traces_prompt_version",
        "ai_reasoning_traces",
        ["prompt_version_id"],
    )
    op.create_index(
        "idx_ai_reasoning_traces_trace_id",
        "ai_reasoning_traces",
        ["trace_id"],
    )
    op.create_index(
        "idx_ai_reasoning_traces_created",
        "ai_reasoning_traces",
        [sa.text("created_at DESC")],
    )

    # --- interaction_logs ---
    op.create_index(
        "idx_interaction_logs_session",
        "interaction_logs",
        ["session_id"],
    )
    op.create_index(
        "idx_interaction_logs_user",
        "interaction_logs",
        ["user_id"],
    )
    op.create_index(
        "idx_interaction_logs_event_type",
        "interaction_logs",
        ["event_type"],
    )
    op.create_index(
        "idx_interaction_logs_created",
        "interaction_logs",
        [sa.text("created_at DESC")],
    )


def downgrade() -> None:
    # ===================================================================
    # Drop in reverse dependency order
    # ===================================================================

    op.drop_table("interaction_logs")
    op.drop_table("ai_reasoning_traces")
    op.drop_table("motivation_messages")
    op.drop_table("explainability_records")
    op.drop_table("recommendation_items")
    op.drop_table("recommendations")
    op.drop_table("scenarios")
    op.drop_table("emotion_analyses")
    op.drop_table("emotion_snapshots")
    op.drop_table("emotion_sessions")
    op.drop_table("users")

    # Drop ENUM types
    _feedback_status_enum.drop(op.get_bind(), checkfirst=True)
    _recommendation_status_enum.drop(op.get_bind(), checkfirst=True)
    _input_method_enum.drop(op.get_bind(), checkfirst=True)
    _session_status_enum.drop(op.get_bind(), checkfirst=True)
