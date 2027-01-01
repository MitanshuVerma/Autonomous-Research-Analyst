"""REST route for reading the latest versioned structured research report."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.schemas.common import ErrorResponse
from app.schemas.report import ReportResponse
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
