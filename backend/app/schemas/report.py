"""Pydantic schemas for structured reports and references."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import AggregateClaimStatus, SourceAccessStatus

ReportSectionKind = Literal[
    "executive_summary",
    "scope_method",
    "findings",
    "agreements_disagreements",
    "gaps_limitations",
    "conclusion",
]


class ReportBlockSchema(BaseModel):
    """One paragraph or clickable factual claim block inside a report section."""

    id: str
    block_type: Literal["paragraph", "claim"]
    text: str
    claim_id: UUID | None = None
    claim_status: AggregateClaimStatus | None = None
    source_ids: list[UUID] = Field(default_factory=list)
    sub_question_id: UUID | None = None


class ReportSectionSchema(BaseModel):
    """Ordered report section containing paragraphs and claim-linked blocks."""

    id: str
    kind: ReportSectionKind
    title: str
    blocks: list[ReportBlockSchema] = Field(default_factory=list)


class ReportReferenceSchema(BaseModel):
    """Citation reference tied strictly to a persisted Source record."""

    source_id: UUID
    citation_key: str
    title: str
    authors: list[str] = Field(default_factory=list)
    publication_date: date | None = None
    venue: str | None = None
    canonical_url: str
    access_status: SourceAccessStatus
    providers: list[str] = Field(default_factory=list)


class ReportResponse(BaseModel):
    """Response payload for GET /api/v1/sessions/{session_id}/report."""

    id: UUID
    session_id: UUID
    title: str
    research_question: str
    version: int
    generated_at: datetime
    sections: list[ReportSectionSchema]
    references: list[ReportReferenceSchema]
    markdown_fallback: str
    model_name: str | None = None
    prompt_version: str | None = None


class EditReportRequest(BaseModel):
    """User instruction to alter the current research report with Gemini."""

    instruction: str = Field(min_length=3, max_length=2000)


class LLMReportEditBlock(BaseModel):
    """Block produced by the Gemini report editor (validated before persistence)."""

    block_type: Literal["paragraph", "claim"]
    text: str
    claim_id: str | None = None
    source_ids: list[str] = Field(default_factory=list)


class LLMReportEditSection(BaseModel):
    """Section produced by the Gemini report editor."""

    kind: ReportSectionKind
    title: str
    blocks: list[LLMReportEditBlock]


class LLMReportEditDraft(BaseModel):
    """Schema-constrained JSON output returned by Gemini when altering a report."""

    title: str
    edit_summary: str
    sections: list[LLMReportEditSection]


class EditReportResponse(BaseModel):
    """Response payload for POST /api/v1/sessions/{session_id}/report/edit."""

    report: ReportResponse
    edit_summary: str
