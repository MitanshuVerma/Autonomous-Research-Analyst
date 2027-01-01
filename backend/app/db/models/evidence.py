"""SQLAlchemy ORM models for search runs, sources, passages, claims, and evidence links."""

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import (
    MAX_GAP_SEARCH_ROUNDS,
    AggregateClaimStatus,
    ClaimType,
    EvidenceRelation,
    PassageType,
    SearchRunStatus,
    SourceAccessStatus,
    SourceType,
)
from app.db.base import Base
from app.db.types import (
    DEFAULT_EMBEDDING_DIMENSION,
    JSONBType,
    embedding_vector_type,
    str_enum_type,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class SearchRun(Base):
    """Audit record for each provider query executed during round 0, 1, or 2."""

    __tablename__ = "search_runs"
    __table_args__ = (
        CheckConstraint(
            f"round_number >= 0 AND round_number <= {MAX_GAP_SEARCH_ROUNDS}",
            name="round_number_bounded",
        ),
        CheckConstraint("result_count >= 0", name="result_count_non_negative"),
        Index("ix_search_runs_session_round", "session_id", "round_number"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sub_question_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sub_questions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    round_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[SearchRunStatus] = mapped_column(
        str_enum_type(SearchRunStatus, name="search_run_status"),
        nullable=False,
        default=SearchRunStatus.PENDING,
    )
    result_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )


class Source(Base):
    """Normalized, deduplicated research source belonging to a session."""

    __tablename__ = "sources"
    __table_args__ = (
        Index("ix_sources_session_doi", "session_id", "doi"),
        Index("ix_sources_session_arxiv", "session_id", "arxiv_id"),
        Index("ix_sources_session_url", "session_id", "canonical_url"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    authors: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)
    abstract: Mapped[str | None] = mapped_column(Text, nullable=True)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    venue: Mapped[str | None] = mapped_column(String(512), nullable=True)
    doi: Mapped[str | None] = mapped_column(String(256), nullable=True)
    arxiv_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    semantic_scholar_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    canonical_url: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[SourceType] = mapped_column(
        str_enum_type(SourceType, name="source_type"),
        nullable=False,
        default=SourceType.OTHER,
    )
    access_status: Mapped[SourceAccessStatus] = mapped_column(
        str_enum_type(SourceAccessStatus, name="source_access_status"),
        nullable=False,
        default=SourceAccessStatus.METADATA_ONLY,
    )
    provider_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, nullable=False, default=dict
    )
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    passages: Mapped[list["SourcePassage"]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class SourcePassage(Base):
    """Exact extracted text passage with source locator and optional embedding."""

    __tablename__ = "source_passages"
    __table_args__ = (
        UniqueConstraint("id", "session_id", name="uq_source_passages_id_session"),
        Index("ix_source_passages_source_page", "source_id", "page_number"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    passage_type: Mapped[PassageType] = mapped_column(
        str_enum_type(PassageType, name="passage_type"),
        nullable=False,
        default=PassageType.ABSTRACT,
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    paragraph_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    start_offset: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_offset: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    embedding: Mapped[list[float] | None] = mapped_column(
        embedding_vector_type(DEFAULT_EMBEDDING_DIMENSION),
        nullable=True,
    )
    embedding_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    embedding_dimension: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    source: Mapped[Source] = relationship(back_populates="passages")


class Claim(Base):
    """Individually verifiable atomic claim extracted from session passages."""

    __tablename__ = "claims"
    __table_args__ = (
        UniqueConstraint("id", "session_id", name="uq_claims_id_session"),
        Index("ix_claims_session_status", "session_id", "aggregate_status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sub_question_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sub_questions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    claim_type: Mapped[ClaimType] = mapped_column(
        str_enum_type(ClaimType, name="claim_type"),
        nullable=False,
        default=ClaimType.FINDING,
    )
    aggregate_status: Mapped[AggregateClaimStatus] = mapped_column(
        str_enum_type(AggregateClaimStatus, name="aggregate_claim_status"),
        nullable=False,
        default=AggregateClaimStatus.NEEDS_REVIEW,
    )
    qualifications: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)
    verification_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    extraction_prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    evidence_links: Mapped[list["ClaimEvidence"]] = relationship(
        back_populates="claim",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="ClaimEvidence.claim_id",
        primaryjoin="Claim.id == ClaimEvidence.claim_id",
    )


class ClaimEvidence(Base):
    """Same-session verification link between one claim and one source passage."""

    __tablename__ = "claim_evidence"
    __table_args__ = (
        # Composite FKs enforce at DB level that claim and passage belong to the same session.
        ForeignKeyConstraint(
            ["claim_id", "session_id"],
            ["claims.id", "claims.session_id"],
            ondelete="CASCADE",
            name="fk_claim_evidence_claim_session",
        ),
        ForeignKeyConstraint(
            ["passage_id", "session_id"],
            ["source_passages.id", "source_passages.session_id"],
            ondelete="CASCADE",
            name="fk_claim_evidence_passage_session",
        ),
        Index("ix_claim_evidence_claim_id", "claim_id"),
        Index("ix_claim_evidence_passage_id", "passage_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    claim_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    passage_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    relation: Mapped[EvidenceRelation] = mapped_column(
        str_enum_type(EvidenceRelation, name="evidence_relation"),
        nullable=False,
    )
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_span: Mapped[str | None] = mapped_column(Text, nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    claim: Mapped[Claim] = relationship(
        back_populates="evidence_links",
        foreign_keys=[claim_id],
        primaryjoin="ClaimEvidence.claim_id == Claim.id",
    )
