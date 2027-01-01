"""Pydantic schemas for normalized sources and search run records."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.enums import PassageType, SearchRunStatus, SourceAccessStatus, SourceType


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
    passage_count: int = 0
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
    error_message: str | None = None
    started_at: datetime | None
    completed_at: datetime | None


class SourcesListResponse(BaseModel):
    """Response envelope returned by GET /api/v1/sessions/{id}/sources."""

    sources: list[SourceResponse]
    search_runs: list[SearchRunResponse] = []
    total_count: int


class PassageResponse(BaseModel):
    """Exact stored source passage and locator metadata for evidence inspection."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    source_id: UUID
    passage_type: PassageType
    text: str
    page_number: int | None
    section_title: str | None
    paragraph_index: int | None
    start_offset: int | None
    end_offset: int | None
    content_hash: str | None
    embedding_model: str | None
    embedding_dimension: int | None
    created_at: datetime
