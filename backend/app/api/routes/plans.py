"""REST routes for reading, editing, and approving versioned research plans."""

from collections.abc import Callable
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.providers.llm import LLMProvider, build_llm_provider
from app.schemas.common import ErrorResponse
from app.schemas.plan import (
    ApprovePlanRequest,
    ApprovePlanResponse,
    ResearchPlanResponse,
    UpdatePlanRequest,
)
from app.services import planner as planner_service

router = APIRouter(prefix="/sessions/{session_id}", tags=["plans"])


def get_llm_provider_factory(request: Request) -> Callable[[], LLMProvider]:
    """Return a lazy LLMProvider factory bound to the active app Settings."""
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    return lambda: build_llm_provider(settings)


@router.get(
    "/plan",
    response_model=ResearchPlanResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
    },
)
async def read_research_plan(
    session_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    llm_factory: Callable[[], LLMProvider] = Depends(get_llm_provider_factory),
) -> ResearchPlanResponse:
    """Return the latest plan version, generating version 1 if the session is still in draft."""
    return await planner_service.get_or_generate_plan(
        db, session_id=session_id, llm_provider_factory=llm_factory
    )


@router.put(
    "/plan",
    response_model=ResearchPlanResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def update_research_plan(
    session_id: UUID,
    payload: UpdatePlanRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ResearchPlanResponse:
    """Persist user edits as a new plan version while preserving history."""
    return await planner_service.update_plan(db, session_id=session_id, payload=payload)


@router.post(
    "/approve-plan",
    response_model=ApprovePlanResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def approve_research_plan(
    session_id: UUID,
    payload: ApprovePlanRequest | None = None,
    db: AsyncSession = Depends(get_db_session),
) -> ApprovePlanResponse:
    """Approve the current research plan version and unlock workflow execution."""
    return await planner_service.approve_plan(
        db,
        session_id=session_id,
        payload=payload or ApprovePlanRequest(),
    )
