"""Single bounded workflow orchestrator coordinating research stages and recovery."""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import (
    ACTIVE_WORKFLOW_STATUSES,
    EventType,
    SessionStatus,
)
from app.db.models.session import ResearchSession
from app.services.event_publisher import publish_event
from app.services.sessions import get_session
from app.services.state_machine import transition_session_status

logger = logging.getLogger("app.services.workflow")

StageHook = Callable[[AsyncSession, ResearchSession], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class WorkflowStageHooks:
    """Injectable async stage runners enabling clean testing and retry-per-stage."""

    search: StageHook | None = None
    extract: StageHook | None = None
    verify: StageHook | None = None
    gap_search: StageHook | None = None
    generate_report: StageHook | None = None


@dataclass(frozen=True, slots=True)
class WorkflowRunResult:
    """Terminal summary returned when a workflow run exits."""

    session_id: UUID
    final_status: SessionStatus
    stages_completed: list[str]
    error_summary: str | None = None


async def _is_cancellation_requested(db: AsyncSession, session_id: UUID) -> bool:
    row = await db.get(ResearchSession, session_id)
    if row is None:
        return False
    await db.refresh(row, attribute_names=["cancel_requested_at"])
    return row.cancel_requested_at is not None


async def _finalize_cancelled(db: AsyncSession, session: ResearchSession) -> None:
    if session.status != SessionStatus.CANCELLED:
        transition_session_status(session, SessionStatus.CANCELLED, current_stage="cancelled")
        await db.commit()


async def run_research_workflow(
    db: AsyncSession,
    *,
    session_id: UUID,
    hooks: WorkflowStageHooks,
) -> WorkflowRunResult:
    """Execute bounded stages in order with cancellation checks and failure recovery."""
    session = await get_session(db, session_id)
    stages_completed: list[str] = []

    ordered_stages: list[tuple[SessionStatus, str, StageHook | None]] = [
        (SessionStatus.SEARCHING, "searching", hooks.search),
        (SessionStatus.EXTRACTING, "extracting", hooks.extract),
        (SessionStatus.VERIFYING, "verifying", hooks.verify),
        (SessionStatus.GAP_SEARCHING, "gap_searching", hooks.gap_search),
        (SessionStatus.GENERATING_REPORT, "generating_report", hooks.generate_report),
    ]

    status_to_index = {st: idx for idx, (st, _name, _hook) in enumerate(ordered_stages)}
    start_index = status_to_index.get(session.status, 0)

    try:
        for target_status, stage_name, hook in ordered_stages[start_index:]:
            if await _is_cancellation_requested(db, session_id):
                session = await get_session(db, session_id)
                await _finalize_cancelled(db, session)
                return WorkflowRunResult(
                    session_id=session_id,
                    final_status=SessionStatus.CANCELLED,
                    stages_completed=stages_completed,
                )

            session = await get_session(db, session_id)
            if session.status != target_status:
                transition_session_status(session, target_status, current_stage=stage_name)
                await db.commit()

            if hook is not None:
                await hook(db, session)
            stages_completed.append(stage_name)

        if await _is_cancellation_requested(db, session_id):
            session = await get_session(db, session_id)
            await _finalize_cancelled(db, session)
            return WorkflowRunResult(
                session_id=session_id,
                final_status=SessionStatus.CANCELLED,
                stages_completed=stages_completed,
            )

        session = await get_session(db, session_id)
        transition_session_status(session, SessionStatus.COMPLETED, current_stage="completed")
        await publish_event(
            db,
            session_id=session_id,
            event_type=EventType.SESSION_COMPLETED,
            payload={"stages_completed": stages_completed},
        )
        await db.commit()
        return WorkflowRunResult(
            session_id=session_id,
            final_status=SessionStatus.COMPLETED,
            stages_completed=stages_completed,
        )
    except Exception as exc:
        logger.exception(
            "workflow.stage_failed",
            extra={"session_id": str(session_id), "error_type": type(exc).__name__},
        )
        await db.rollback()
        session = await get_session(db, session_id)
        safe_message = f"Workflow failed during stage '{session.current_stage or 'unknown'}'."
        if session.status not in {
            SessionStatus.COMPLETED,
            SessionStatus.FAILED,
            SessionStatus.CANCELLED,
        }:
            transition_session_status(
                session,
                SessionStatus.FAILED,
                current_stage="failed",
                error_summary=safe_message,
            )
            await publish_event(
                db,
                session_id=session_id,
                event_type=EventType.SESSION_FAILED,
                payload={
                    "stage": session.current_stage,
                    "error_message": safe_message,
                },
            )
            await db.commit()
        return WorkflowRunResult(
            session_id=session_id,
            final_status=SessionStatus.FAILED,
            stages_completed=stages_completed,
            error_summary=safe_message,
        )


async def detect_interrupted_sessions(
    db: AsyncSession,
    *,
    stale_after_seconds: int = 900,
) -> list[UUID]:
    """Detect active sessions stuck past timeout (e.g. after restart) and mark failed honestly."""
    cutoff = datetime.now(UTC) - timedelta(seconds=stale_after_seconds)
    stmt = select(ResearchSession).where(
        ResearchSession.status.in_(tuple(ACTIVE_WORKFLOW_STATUSES)),
        ResearchSession.updated_at < cutoff,
    )
    stale_sessions = list((await db.execute(stmt)).scalars().all())
    marked: list[UUID] = []

    for session in stale_sessions:
        message = (
            "Workflow appears interrupted after a process restart or timeout. "
            "No in-memory task survived; review persisted progress or start a retry."
        )
        transition_session_status(
            session,
            SessionStatus.FAILED,
            current_stage="interrupted",
            error_summary=message,
        )
        await publish_event(
            db,
            session_id=session.id,
            event_type=EventType.SESSION_FAILED,
            payload={"reason": "interrupted", "error_message": message},
        )
        marked.append(session.id)

    if marked:
        await db.commit()
    return marked
