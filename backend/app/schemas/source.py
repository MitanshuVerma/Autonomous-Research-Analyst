"""Pydantic schemas for normalized sources and search run records."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.enums import SearchRunStatus, SourceAccessStatus, SourceType


class SourceResponse(BaseModel):
    """Normalized, deduplicated source returned by GET /api/v1/sessions/{id}/sources."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    title: str
    authors: list[str]
    abstract: str | None
    publication_date: date | None
    venue: str | None
    doi: str | None
    arxiv_id: str | None
    semantic_scholar_id: str | None
    canonical_url: str
    source_type: SourceType
    access_status: SourceAccessStatus
    providers: list[str]
    provider_metadata: dict[str, Any]
    content_hash: str | None
    created_at: datetime
    updated_at: datetime


class SearchRunResponse(BaseModel):
    """Provider search execution audit record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    sub_question_id: UUID | None
    provider: str
    query: str
    round_number: int
    status: SearchRunStatus
    result_count: int
    duration_ms: int | None
    error_code: str | None
    error_summary: str | None
    started_at: datetime | None
    completed_at: datetime | None
