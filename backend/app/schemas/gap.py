"""Pydantic schemas for evidence-gap detection and bounded follow-up search summaries."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

GapStatus = Literal["resolved", "partially_resolved", "unresolved"]
GapPriority = Literal["high", "medium", "low"]
GapStopReason = Literal[
    "no_gaps_detected",
    "all_gaps_resolved",
    "no_new_evidence",
    "round_limit_reached",
    "provider_unavailable",
    "cancelled",
]


class EvidenceGapRecord(BaseModel):
    """One detected material gap with reason, priority, and linked IDs."""

    id: str
    sub_question_id: UUID | None = None
    claim_ids: list[UUID] = Field(default_factory=list)
    gap_type: Literal[
        "missing_passages",
        "unsupported_claim",
        "disputed_claim",
        "abstract_or_snippet_only",
    ]
    priority: GapPriority
    description: str
    status: GapStatus = "unresolved"
    trigger_round: int = 0
    resolution_note: str | None = None
    suggested_queries: list[str] = Field(default_factory=list)


class GapSearchRoundRecord(BaseModel):
    """Summary of one search round (0 initial, 1 or 2 follow-up)."""

    round_number: int = Field(..., ge=0, le=2)
    triggered_by_gap_ids: list[str] = Field(default_factory=list)
    trigger_reason: str | None = None
    queries: list[str] = Field(default_factory=list)
    new_sources_found: int = 0
    new_passages_found: int = 0
    stopped_early: bool = False
    stop_reason: GapStopReason | None = None
    note: str | None = None


class GapSearchSummary(BaseModel):
    """Bounded evidence-gap search summary compatible with the frontend contract."""

    ran: bool
    max_rounds: int = Field(default=2, ge=0, le=2)
    rounds_completed: int = Field(default=0, ge=0, le=2)
    stop_reason: GapStopReason | None = None
    stopped_early: bool = False
    rounds: list[GapSearchRoundRecord] = Field(default_factory=list)
    gaps: list[EvidenceGapRecord] = Field(default_factory=list)
