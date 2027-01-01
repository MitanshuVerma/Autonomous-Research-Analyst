"""Service layer for creating, retrieving, and cancelling research sessions."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import EventType, SessionStatus
from app.core.errors import NotFoundError
from app.db.models.session import ResearchSession
from app.schemas.session import CreateSessionRequest
from app.services.event_publisher import publish_event
from app.services.state_machine import request_session_cancellation


async def create_session(db: AsyncSession, payload: CreateSessionRequest) -> ResearchSession:
    """Atomically persist a new research session and its `session.created` event."""
    scope_json = payload.scope.model_dump(mode="json")
    session = ResearchSession(
        research_question=payload.research_question,
        status=SessionStatus.DRAFT,
        scope_config=scope_json,
        current_stage=SessionStatus.DRAFT.value,
    )
    db.add(session)
    await db.flush()

    await publish_event(
        db,
        session_id=session.id,
        event_type=EventType.SESSION_CREATED,
        payload={
            "status": session.status.value,
            "current_stage": session.current_stage,
        },
    )
    await db.commit()
    await db.refresh(session)
    return session


async def get_session(db: AsyncSession, session_id: UUID) -> ResearchSession:
    """Fetch a research session by UUID or raise NotFoundError (404)."""
    stmt = select(ResearchSession).where(ResearchSession.id == session_id)
    session = (await db.execute(stmt)).scalar_one_or_none()
    if session is None:
        raise NotFoundError(f"Research session '{session_id}' was not found.")
    return session


async def cancel_session(db: AsyncSession, session_id: UUID) -> ResearchSession:
    """Request cancellation on an existing non-terminal research session."""
    session = await get_session(db, session_id)
    request_session_cancellation(session)
    await db.commit()
    await db.refresh(session)
    return session
