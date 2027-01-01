"""REST routes for reading and AI-editing the versioned structured research report."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.providers.llm import build_llm_provider
from app.schemas.common import ErrorResponse
from app.schemas.report import EditReportRequest, EditReportResponse, ReportResponse
from app.services.report_edit import edit_report_with_ai
from app.services.report_generation import get_latest_report

router = APIRouter(tags=["reports"])


@router.get(
    "/sessions/{session_id}/report",
    response_model=ReportResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def read_session_report(
    session_id: UUID,
    db: AsyncSession = Depends(get_db_session),
) -> ReportResponse:
    """Return the latest versioned structured report with Markdown fallback."""
    return await get_latest_report(db, session_id=session_id)


@router.post(
    "/sessions/{session_id}/report/edit",
    response_model=EditReportResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
    },
)
async def edit_session_report(
    session_id: UUID,
    payload: EditReportRequest,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> EditReportResponse:
    """Alter the current report using Gemini based on the user's instruction."""
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    llm_provider = build_llm_provider(settings)
    return await edit_report_with_ai(
        db,
        session_id=session_id,
        instruction=payload.instruction,
        llm_provider=llm_provider,
    )
