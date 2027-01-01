"""REST routes for listing normalized session sources, search runs, and stored passages."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import SourceAccessStatus, SourceType
from app.db.models.evidence import SourcePassage
from app.db.session import get_db_session
from app.schemas.common import ErrorResponse
from app.schemas.source import (
    PassageResponse,
    SearchRunResponse,
    SourceResponse,
    SourcesListResponse,
)
from app.services.retrieval import list_source_passages
from app.services.search import (
    extract_provider_names,
    list_session_search_runs,
    list_session_sources,
)

router = APIRouter(prefix="/sessions/{session_id}", tags=["sources"])


@router.get(
    "/sources",
    response_model=SourcesListResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def read_session_sources(
    session_id: UUID,
    access_status: SourceAccessStatus | None = Query(default=None),
    source_type: SourceType | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> SourcesListResponse:
    """List normalized, deduplicated sources and provider search runs for a research session."""
    sources = await list_session_sources(
        db,
        session_id=session_id,
        access_status=access_status,
        source_type=source_type,
    )
    runs = await list_session_search_runs(db, session_id=session_id)

    counts_rows = (
        await db.execute(
            select(SourcePassage.source_id, func.count(SourcePassage.id))
            .where(SourcePassage.session_id == session_id)
            .group_by(SourcePassage.source_id)
        )
    ).all()
    passage_counts = {src_id: int(cnt) for src_id, cnt in counts_rows}

    source_items = [
        SourceResponse(
            id=src.id,
            session_id=src.session_id,
            title=src.title,
            authors=list(src.authors or []),
            abstract=src.abstract,
            publication_date=src.publication_date,
            venue=src.venue,
            doi=src.doi,
            arxiv_id=src.arxiv_id,
            semantic_scholar_id=src.semantic_scholar_id,
            canonical_url=src.canonical_url,
            source_type=src.source_type,
            access_status=src.access_status,
            providers=extract_provider_names(src.provider_metadata),
            provider_metadata=dict(src.provider_metadata or {}),
            content_hash=src.content_hash,
            passage_count=passage_counts.get(src.id, 0),
            created_at=src.created_at,
            updated_at=src.updated_at,
        )
        for src in sources
    ]

    run_items = [
        SearchRunResponse(
            id=run.id,
            session_id=run.session_id,
            sub_question_id=run.sub_question_id,
            provider=run.provider,
            query=run.query,
            round_number=run.round_number,
            status=run.status,
            result_count=run.result_count,
            duration_ms=run.duration_ms,
            error_code=run.error_code,
            error_summary=run.error_summary,
            error_message=run.error_summary,
            started_at=run.started_at,
            completed_at=run.completed_at,
        )
        for run in runs
    ]

    return SourcesListResponse(
        sources=source_items,
        search_runs=run_items,
        total_count=len(source_items),
    )


@router.get(
    "/sources/{source_id}/passages",
    response_model=list[PassageResponse],
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def read_source_passages(
    session_id: UUID,
    source_id: UUID,
    db: AsyncSession = Depends(get_db_session),
) -> list[PassageResponse]:
    """Retrieve exact stored passages and locators for one session-scoped source."""
    passages = await list_source_passages(db, session_id=session_id, source_id=source_id)
    return [PassageResponse.model_validate(passage) for passage in passages]
