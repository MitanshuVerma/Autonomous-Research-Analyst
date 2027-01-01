"""Create Phase 2 domain schema tables, constraints, and indexes.

Revision ID: 0002_domain_schema
Revises: 0001_enable_pgvector
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0002_domain_schema"
down_revision: str | Sequence[str] | None = "0001_enable_pgvector"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
EMBEDDING_TYPE = Vector(768).with_variant(sa.JSON(), "sqlite")

SESSION_STATUS_VALUES = (
    "draft",
    "planning",
    "awaiting_approval",
    "searching",
    "extracting",
    "verifying",
    "gap_searching",
    "generating_report",
    "completed",
    "failed",
    "cancelled",
)
SUB_QUESTION_STATUS_VALUES = ("pending", "searching", "completed", "failed")
EVENT_TYPE_VALUES = (
    "session.created",
    "plan.generated",
    "plan.approved",
    "search.started",
    "search.completed",
    "source.added",
    "passage.extracted",
    "claim.extracted",
    "claim.verified",
    "gap_search.started",
    "gap_search.completed",
    "report.generated",
    "session.completed",
    "session.failed",
)
SEARCH_RUN_STATUS_VALUES = ("pending", "running", "completed", "failed", "rate_limited")
SOURCE_TYPE_VALUES = ("paper", "preprint", "institutional_report", "webpage", "other")
SOURCE_ACCESS_VALUES = (
    "metadata_only",
    "abstract_only",
    "full_text_accessible",
    "inaccessible",
)
PASSAGE_TYPE_VALUES = ("full_text", "abstract", "snippet")
CLAIM_TYPE_VALUES = (
    "finding",
    "comparison",
    "definition",
    "limitation",
    "implication",
    "other",
)
CLAIM_STATUS_VALUES = (
    "supported",
    "contradicted",
    "unsupported",
    "disputed",
    "needs_review",
)
EVIDENCE_RELATION_VALUES = (
    "supports",
    "contradicts",
    "mentions_only",
    "unrelated",
    "unclear",
)
MESSAGE_ROLE_VALUES = ("user", "assistant")


def _enum(values: tuple[str, ...], name: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False)


def upgrade() -> None:
    op.create_table(
        "research_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("research_question", sa.Text(), nullable=False),
        sa.Column("status", _enum(SESSION_STATUS_VALUES, "session_status"), nullable=False),
        sa.Column("scope_config", JSON_TYPE, nullable=False),
        sa.Column("current_stage", sa.String(length=64), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("active_run_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("cancel_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_sessions")),
    )
    op.create_index(
        op.f("ix_research_sessions_status"), "research_sessions", ["status"], unique=False
    )
    op.create_index(
        op.f("ix_research_sessions_created_at"), "research_sessions", ["created_at"], unique=False
    )

    op.create_table(
        "research_plans",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("plan_json", JSON_TYPE, nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=True),
        sa.Column("prompt_version", sa.String(length=64), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version >= 1", name=op.f("ck_research_plans_version_positive")),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["research_sessions.id"],
            name=op.f("fk_research_plans_session_id_research_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_research_plans")),
        sa.UniqueConstraint("session_id", "version", name="uq_research_plans_session_version"),
    )
    op.create_index(
        op.f("ix_research_plans_session_id"), "research_plans", ["session_id"], unique=False
    )

    op.create_table(
        "sub_questions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("plan_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("search_queries", JSON_TYPE, nullable=False),
        sa.Column("inclusion_criteria", JSON_TYPE, nullable=False),
        sa.Column("exclusion_criteria", JSON_TYPE, nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column(
            "status", _enum(SUB_QUESTION_STATUS_VALUES, "sub_question_status"), nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "display_order >= 0", name=op.f("ck_sub_questions_display_order_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["research_plans.id"],
            name=op.f("fk_sub_questions_plan_id_research_plans"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sub_questions")),
    )
    op.create_index(op.f("ix_sub_questions_plan_id"), "sub_questions", ["plan_id"], unique=False)

    op.create_table(
        "workflow_events",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("event_type", _enum(EVENT_TYPE_VALUES, "workflow_event_type"), nullable=False),
        sa.Column("event_payload", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "sequence_number >= 1", name=op.f("ck_workflow_events_sequence_number_positive")
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["research_sessions.id"],
            name=op.f("fk_workflow_events_session_id_research_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workflow_events")),
        sa.UniqueConstraint("session_id", "sequence_number", name="uq_workflow_events_session_seq"),
    )
    op.create_index(
        op.f("ix_workflow_events_session_id"), "workflow_events", ["session_id"], unique=False
    )
    op.create_index(
        op.f("ix_workflow_events_event_type"), "workflow_events", ["event_type"], unique=False
    )
    op.create_index(
        "ix_workflow_events_session_created",
        "workflow_events",
        ["session_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "search_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("sub_question_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("status", _enum(SEARCH_RUN_STATUS_VALUES, "search_run_status"), nullable=False),
        sa.Column("result_count", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "round_number >= 0 AND round_number <= 2",
            name=op.f("ck_search_runs_round_number_bounded"),
        ),
        sa.CheckConstraint(
            "result_count >= 0", name=op.f("ck_search_runs_result_count_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["research_sessions.id"],
            name=op.f("fk_search_runs_session_id_research_sessions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["sub_question_id"],
            ["sub_questions.id"],
            name=op.f("fk_search_runs_sub_question_id_sub_questions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_search_runs")),
    )
    op.create_index(op.f("ix_search_runs_session_id"), "search_runs", ["session_id"], unique=False)
    op.create_index(
        op.f("ix_search_runs_sub_question_id"), "search_runs", ["sub_question_id"], unique=False
    )
    op.create_index(op.f("ix_search_runs_provider"), "search_runs", ["provider"], unique=False)
    op.create_index(
        "ix_search_runs_session_round", "search_runs", ["session_id", "round_number"], unique=False
    )

    op.create_table(
        "sources",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("authors", JSON_TYPE, nullable=False),
        sa.Column("abstract", sa.Text(), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("venue", sa.String(length=512), nullable=True),
        sa.Column("doi", sa.String(length=256), nullable=True),
        sa.Column("arxiv_id", sa.String(length=128), nullable=True),
        sa.Column("semantic_scholar_id", sa.String(length=128), nullable=True),
        sa.Column("canonical_url", sa.Text(), nullable=False),
        sa.Column("source_type", _enum(SOURCE_TYPE_VALUES, "source_type"), nullable=False),
        sa.Column(
            "access_status", _enum(SOURCE_ACCESS_VALUES, "source_access_status"), nullable=False
        ),
        sa.Column("provider_metadata", JSON_TYPE, nullable=False),
        sa.Column("content_hash", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["research_sessions.id"],
            name=op.f("fk_sources_session_id_research_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sources")),
    )
    op.create_index(op.f("ix_sources_session_id"), "sources", ["session_id"], unique=False)
    op.create_index("ix_sources_session_doi", "sources", ["session_id", "doi"], unique=False)
    op.create_index("ix_sources_session_arxiv", "sources", ["session_id", "arxiv_id"], unique=False)
    op.create_index(
        "ix_sources_session_url", "sources", ["session_id", "canonical_url"], unique=False
    )

    op.create_table(
        "source_passages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("passage_type", _enum(PASSAGE_TYPE_VALUES, "passage_type"), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section_title", sa.String(length=512), nullable=True),
        sa.Column("paragraph_index", sa.Integer(), nullable=True),
        sa.Column("start_offset", sa.Integer(), nullable=True),
        sa.Column("end_offset", sa.Integer(), nullable=True),
        sa.Column("content_hash", sa.String(length=128), nullable=True),
        sa.Column("embedding", EMBEDDING_TYPE, nullable=True),
        sa.Column("embedding_model", sa.String(length=128), nullable=True),
        sa.Column("embedding_dimension", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["research_sessions.id"],
            name=op.f("fk_source_passages_session_id_research_sessions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name=op.f("fk_source_passages_source_id_sources"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_passages")),
        sa.UniqueConstraint("id", "session_id", name="uq_source_passages_id_session"),
    )
    op.create_index(
        op.f("ix_source_passages_session_id"), "source_passages", ["session_id"], unique=False
    )
    op.create_index(
        op.f("ix_source_passages_source_id"), "source_passages", ["source_id"], unique=False
    )
    op.create_index(
        "ix_source_passages_source_page",
        "source_passages",
        ["source_id", "page_number"],
        unique=False,
    )

    op.create_table(
        "claims",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("sub_question_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("claim_type", _enum(CLAIM_TYPE_VALUES, "claim_type"), nullable=False),
        sa.Column(
            "aggregate_status", _enum(CLAIM_STATUS_VALUES, "aggregate_claim_status"), nullable=False
        ),
        sa.Column("qualifications", JSON_TYPE, nullable=False),
        sa.Column("verification_rationale", sa.Text(), nullable=True),
        sa.Column("extraction_model", sa.String(length=128), nullable=True),
        sa.Column("extraction_prompt_version", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["research_sessions.id"],
            name=op.f("fk_claims_session_id_research_sessions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["sub_question_id"],
            ["sub_questions.id"],
            name=op.f("fk_claims_sub_question_id_sub_questions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_claims")),
        sa.UniqueConstraint("id", "session_id", name="uq_claims_id_session"),
    )
    op.create_index(op.f("ix_claims_session_id"), "claims", ["session_id"], unique=False)
    op.create_index(op.f("ix_claims_sub_question_id"), "claims", ["sub_question_id"], unique=False)
    op.create_index(
        "ix_claims_session_status", "claims", ["session_id", "aggregate_status"], unique=False
    )

    op.create_table(
        "claim_evidence",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("claim_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("passage_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "relation", _enum(EVIDENCE_RELATION_VALUES, "evidence_relation"), nullable=False
        ),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("evidence_span", sa.Text(), nullable=True),
        sa.Column("model_name", sa.String(length=128), nullable=True),
        sa.Column("prompt_version", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["research_sessions.id"],
            name=op.f("fk_claim_evidence_session_id_research_sessions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["claim_id", "session_id"],
            ["claims.id", "claims.session_id"],
            name="fk_claim_evidence_claim_session",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["passage_id", "session_id"],
            ["source_passages.id", "source_passages.session_id"],
            name="fk_claim_evidence_passage_session",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_claim_evidence")),
    )
    op.create_index(
        op.f("ix_claim_evidence_session_id"), "claim_evidence", ["session_id"], unique=False
    )
    op.create_index("ix_claim_evidence_claim_id", "claim_evidence", ["claim_id"], unique=False)
    op.create_index("ix_claim_evidence_passage_id", "claim_evidence", ["passage_id"], unique=False)

    op.create_table(
        "reports",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content_markdown", sa.Text(), nullable=False),
        sa.Column("structured_content", JSON_TYPE, nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=True),
        sa.Column("prompt_version", sa.String(length=64), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version >= 1", name=op.f("ck_reports_version_positive")),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["research_sessions.id"],
            name=op.f("fk_reports_session_id_research_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reports")),
        sa.UniqueConstraint("session_id", "version", name="uq_reports_session_version"),
    )
    op.create_index(op.f("ix_reports_session_id"), "reports", ["session_id"], unique=False)

    op.create_table(
        "follow_up_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("role", _enum(MESSAGE_ROLE_VALUES, "message_role"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("citation_refs", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["research_sessions.id"],
            name=op.f("fk_follow_up_messages_session_id_research_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_follow_up_messages")),
    )
    op.create_index(
        op.f("ix_follow_up_messages_session_id"),
        "follow_up_messages",
        ["session_id"],
        unique=False,
    )
    op.create_index(
        "ix_follow_up_messages_session_created",
        "follow_up_messages",
        ["session_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("follow_up_messages")
    op.drop_table("reports")
    op.drop_table("claim_evidence")
    op.drop_table("claims")
    op.drop_table("source_passages")
    op.drop_table("sources")
    op.drop_table("search_runs")
    op.drop_table("workflow_events")
    op.drop_table("sub_questions")
    op.drop_table("research_plans")
    op.drop_table("research_sessions")
