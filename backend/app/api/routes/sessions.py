"""REST routes for research session create, read, and cancel lifecycle."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.schemas.common import ErrorResponse
from app.schemas.session import CreateSessionRequest, ResearchSessionResponse
from app.services import sessions as session_service

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post(
    "",
    response_model=ResearchSessionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
    },
)
async def create_research_session(
    payload: CreateSessionRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ResearchSessionResponse:
    """Create and persist a new research session in `draft` status."""
    session = await session_service.create_session(db, payload)
    return ResearchSessionResponse.model_validate(session)


@router.get(
    "/{session_id}",
    response_model=ResearchSessionResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def read_research_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_db_session),
) -> ResearchSessionResponse:
    """Retrieve a persisted research session and its current workflow status."""
    session = await session_service.get_session(db, session_id)
    return ResearchSessionResponse.model_validate(session)


@router.post(
    "/{session_id}/cancel",
    response_model=ResearchSessionResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
    },
)
async def cancel_research_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_db_session),
) -> ResearchSessionResponse:
    """Cancel a non-terminal research session or record a cancellation request."""
    session = await session_service.cancel_session(db, session_id)
    return ResearchSessionResponse.model_validate(session)
