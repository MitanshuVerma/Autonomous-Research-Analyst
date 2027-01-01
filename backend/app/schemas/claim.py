"""Pydantic schemas for extracted atomic claims and session claim listings."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import AggregateClaimStatus, ClaimType, SourceAccessStatus


class ExtractedClaimDraft(BaseModel):
    """One atomic claim proposition produced by the extraction model."""

    claim_text: str = Field(..., min_length=12, max_length=600)
    claim_type: ClaimType = ClaimType.FINDING
    passage_ids: list[UUID] = Field(..., min_length=1, max_length=10)
    qualifications: list[str] = Field(default_factory=list, max_length=12)
    extraction_rationale: str = Field(..., min_length=5, max_length=600)

    @field_validator("claim_text", "extraction_rationale", mode="before")
    @classmethod
    def _collapse_whitespace(cls, value: object) -> object:
        if isinstance(value, str):
            return " ".join(value.split())
        return value

    @field_validator("passage_ids")
    @classmethod
    def _dedupe_passage_ids(cls, value: list[UUID]) -> list[UUID]:
        return list(dict.fromkeys(value))

    @field_validator("qualifications")
    @classmethod
    def _clean_qualifications(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in value:
            norm = " ".join(item.split())
            if not norm:
                continue
            key = norm.lower()
            if key not in seen:
                seen.add(key)
                cleaned.append(norm)
        return cleaned


class ExtractedClaimsBatch(BaseModel):
    """Schema-constrained batch returned by the claim extraction LLM call."""

    claims: list[ExtractedClaimDraft] = Field(default_factory=list, max_length=25)


class ClaimResponse(BaseModel):
    """Persisted claim representation returned by GET /api/v1/sessions/{id}/claims."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    sub_question_id: UUID | None
    sub_question_text: str | None = None
    claim_text: str
    claim_type: ClaimType
    aggregate_status: AggregateClaimStatus
    verified: bool = False
    qualifications: list[str]
    verification_rationale: str | None
    linked_source_count: int = 0
    linked_passage_count: int = 0
    source_access_statuses: list[SourceAccessStatus] = Field(default_factory=list)
    extraction_model: str | None
    extraction_prompt_version: str | None
    passage_ids: list[UUID]
    created_at: datetime
    updated_at: datetime


class ClaimsListResponse(BaseModel):
    """Response envelope returned by GET /api/v1/sessions/{id}/claims."""

    claims: list[ClaimResponse]
    total_count: int
