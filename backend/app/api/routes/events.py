"""SSE progress stream endpoint with monotonic sequence replay and reconnect support."""

import json
from collections.abc import AsyncGenerator
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import EventType
from app.db.models.session import WorkflowEvent
from app.db.session import get_db_session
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
    after_sequence: int = Query(default=0, ge=0),
    last_event_id: str | None = Query(default=None),
    last_event_id_header: str | None = Header(default=None, alias="Last-Event-ID"),
    db: AsyncSession = Depends(get_db_session),
) -> StreamingResponse:
    """Stream persisted, ordered workflow events for a session as Server-Sent Events."""
    await get_session(db, session_id)
    start_after = _parse_after_sequence(after_sequence, last_event_id, last_event_id_header)
    events = await list_session_events(db, session_id=session_id, after_sequence=start_after)

    async def _event_generator() -> AsyncGenerator[str, None]:
        for event in events:
            yield _format_sse_frame(event)
            if event.event_type in _TERMINAL_EVENTS:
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
