"""Pydantic schemas for grounded follow-up Q&A matching the frontend wire contract."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import AggregateClaimStatus, EvidenceRelation


class FollowUpCitationSchema(BaseModel):
    """Citation reference linked strictly by stable claim_id."""

    claim_id: UUID
    label: str
    claim_status: AggregateClaimStatus
    relation: EvidenceRelation | None = None
    source_title: str | None = None


class AskFollowUpRequest(BaseModel):
    """Request body for POST /api/v1/sessions/{session_id}/follow-ups."""

    question: str = Field(..., min_length=3, max_length=1000)


class AskFollowUpResponse(BaseModel):
    """Response body for POST /api/v1/sessions/{session_id}/follow-ups."""

    id: UUID
    session_id: UUID
    question: str
    answer_blocks: list[str]
    citations: list[FollowUpCitationSchema]
    insufficient_evidence: bool
    has_contradictory_evidence: bool = False
    used_new_search: bool = False
    created_at: datetime
