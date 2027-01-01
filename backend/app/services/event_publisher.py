"""Persisted workflow-event publisher with monotonic per-session sequence numbers."""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import EventType
from app.core.logging import redact_value
from app.db.models.session import WorkflowEvent


async def publish_event(
    db: AsyncSession,
    *,
    session_id: UUID,
    event_type: EventType,
    payload: dict[str, Any] | None = None,
) -> WorkflowEvent:
    """Append a sequenced workflow event inside the caller's DB transaction.

    Note: Caller is responsible for committing the transaction so state updates
    and their emitted events persist atomically.
    """
    max_seq_stmt = select(func.coalesce(func.max(WorkflowEvent.sequence_number), 0)).where(
        WorkflowEvent.session_id == session_id
    )
    current_max = int((await db.execute(max_seq_stmt)).scalar_one())
    safe_payload = redact_value(payload or {})

    event = WorkflowEvent(
        session_id=session_id,
        sequence_number=current_max + 1,
        event_type=event_type,
        event_payload=safe_payload,
    )
    db.add(event)
    await db.flush()
    return event


async def list_session_events(
    db: AsyncSession,
    *,
    session_id: UUID,
    after_sequence: int = 0,
    limit: int = 200,
) -> list[WorkflowEvent]:
    """Return ordered workflow events for a session strictly after `after_sequence`."""
    stmt = (
        select(WorkflowEvent)
        .where(
            WorkflowEvent.session_id == session_id,
            WorkflowEvent.sequence_number > after_sequence,
        )
        .order_by(WorkflowEvent.sequence_number.asc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())
