"""SSE progress stream endpoint with monotonic sequence replay and live tailing."""

import asyncio
import contextlib
import json
from collections.abc import AsyncGenerator
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.enums import TERMINAL_SESSION_STATUSES, EventType
from app.db.models.session import ResearchSession, WorkflowEvent
from app.db.session import DatabaseManager, db_manager, get_db_session
from app.schemas.common import ErrorResponse
from app.services.event_publisher import list_session_events
from app.services.sessions import get_session

router = APIRouter(tags=["events"])

_TERMINAL_EVENTS: frozenset[EventType] = frozenset(
    {EventType.SESSION_COMPLETED, EventType.SESSION_FAILED}
)


def _format_sse_frame(event: WorkflowEvent) -> str:
    payload = {
        "id": str(event.id),
        "sequence": event.sequence_number,
        "session_id": str(event.session_id),
        "event_type": event.event_type.value,
        "timestamp": event.created_at.isoformat(),
        **(event.event_payload or {}),
    }
    return (
        f"id: {event.sequence_number}\n"
        f"event: {event.event_type.value}\n"
        f"data: {json.dumps(payload)}\n\n"
    )


def _parse_after_sequence(
    after_sequence: int,
    last_event_id_query: str | None,
    last_event_id_header: str | None,
) -> int:
    cursor = max(0, after_sequence)
    for raw in (last_event_id_header, last_event_id_query):
        if raw and raw.strip().isdigit():
            cursor = max(cursor, int(raw.strip()))
    return cursor


@router.get(
    "/sessions/{session_id}/events",
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def stream_session_events(
    session_id: UUID,
    request: Request,
    after_sequence: int = Query(default=0, ge=0),
    last_event_id: str | None = Query(default=None),
    replay_only: bool = Query(default=False),
    last_event_id_header: str | None = Header(default=None, alias="Last-Event-ID"),
    db: AsyncSession = Depends(get_db_session),
) -> StreamingResponse:
    """Stream persisted workflow events as SSE and tail live updates while active."""
    session = await get_session(db, session_id)
    start_after = _parse_after_sequence(after_sequence, last_event_id, last_event_id_header)
    initial_events = await list_session_events(
        db, session_id=session_id, after_sequence=start_after
    )

    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    manager: DatabaseManager = getattr(request.app.state, "db_manager", None) or db_manager
    should_tail = (
        not replay_only
        and settings.app_env != "test"
        and manager.is_configured
        and session.status not in TERMINAL_SESSION_STATUSES
    )

    async def _event_generator() -> AsyncGenerator[str, None]:
        cursor = start_after
        for event in initial_events:
            cursor = max(cursor, event.sequence_number)
            yield _format_sse_frame(event)
            if event.event_type in _TERMINAL_EVENTS:
                return

        if not should_tail:
            return

        # Live tailing loop: polls DB every 1s until terminal event or client disconnect.
        for _ in range(300):
            if await request.is_disconnected():
                return
            await asyncio.sleep(1.0)
            async with contextlib.aclosing(manager.session()) as session_gen:
                poll_db = await session_gen.__anext__()
                new_events = await list_session_events(
                    poll_db, session_id=session_id, after_sequence=cursor
                )
                current = await poll_db.get(ResearchSession, session_id)
                is_terminal = current is None or current.status in TERMINAL_SESSION_STATUSES
            for event in new_events:
                cursor = max(cursor, event.sequence_number)
                yield _format_sse_frame(event)
                if event.event_type in _TERMINAL_EVENTS:
                    return
            if is_terminal:
                return

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
