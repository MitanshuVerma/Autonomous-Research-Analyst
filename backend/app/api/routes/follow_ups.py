"""REST routes for grounded follow-up Q&A and Markdown report export (P1)."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.schemas.common import ErrorResponse
from app.schemas.follow_up import AskFollowUpRequest, AskFollowUpResponse
from app.services.follow_up import answer_follow_up_question
from app.services.report_generation import get_latest_report

router = APIRouter(tags=["follow-ups"])


@router.post(
    "/sessions/{session_id}/follow-ups",
    response_model=AskFollowUpResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def create_follow_up(
    session_id: UUID,
    payload: AskFollowUpRequest,
    db: AsyncSession = Depends(get_db_session),
) -> AskFollowUpResponse:
    """Answer a follow-up question strictly from one session's stored research set."""
    return await answer_follow_up_question(
        db,
        session_id=session_id,
        question=payload.question,
    )


@router.get(
    "/sessions/{session_id}/export.md",
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def export_report_markdown(
    session_id: UUID,
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    """Download the latest versioned report as Markdown (never exposes prompts or secrets)."""
    report = await get_latest_report(db, session_id=session_id)
    filename = f"veritas-report-{session_id}.md"
    return Response(
        content=report.markdown_fallback,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )
