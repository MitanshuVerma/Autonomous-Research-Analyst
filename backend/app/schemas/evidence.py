"""Pydantic schemas for claim verification verdicts and GET /api/v1/claims/{claim_id}."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import (
    AggregateClaimStatus,
    ClaimType,
    EvidenceRelation,
    PassageType,
    SourceAccessStatus,
    SourceType,
)


class VerificationVerdictDraft(BaseModel):
    """Structured output returned by the claim-passage verifier LLM."""

    relation: EvidenceRelation
    rationale: str = Field(..., min_length=5, max_length=800)
    exact_quote: str | None = Field(default=None, max_length=800)

    @field_validator("rationale", mode="before")
    @classmethod
    def _collapse_rationale(cls, value: object) -> object:
        if isinstance(value, str):
            return " ".join(value.split())
        return value

    @field_validator("exact_quote", mode="before")
    @classmethod
    def _normalize_quote(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class EvidenceSourceSummary(BaseModel):
    """Source metadata embedded with an evidence item."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    authors: list[str]
    publication_date: date | None
    venue: str | None
    canonical_url: str
    source_type: SourceType
    access_status: SourceAccessStatus
    providers: list[str] = Field(default_factory=list)


class EvidencePassageSummary(BaseModel):
    """Exact stored passage metadata and verbatim text."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: UUID
    text: str
    passage_type: PassageType
    page_number: int | None
    section_title: str | None
    paragraph_index: int | None
    start_offset: int | None
    end_offset: int | None


class ClaimEvidenceItemResponse(BaseModel):
    """One verified (or unverified) claim-to-passage evidence link."""

    id: UUID
    claim_id: UUID
    passage_id: UUID
    source_id: UUID
    relation: EvidenceRelation
    rationale: str
    evidence_span: str | None
    span_validated: bool
    model_name: str | None
    prompt_version: str | None
    created_at: datetime
    passage: EvidencePassageSummary
    source: EvidenceSourceSummary


class ClaimDetailResponse(BaseModel):
    """Full claim verification detail returned by GET /api/v1/claims/{claim_id}."""

    id: UUID
    session_id: UUID
    sub_question_id: UUID | None
    claim_text: str
    claim_type: ClaimType
    aggregate_status: AggregateClaimStatus
    qualifications: list[str]
    verification_rationale: str | None
    extraction_model: str | None
    extraction_prompt_version: str | None
    created_at: datetime
    updated_at: datetime
    evidence: list[ClaimEvidenceItemResponse]
    evidence_note: str = (
        "Aggregate statuses reflect collected source passages only — not universal truth "
        "or complete literature coverage."
    )
