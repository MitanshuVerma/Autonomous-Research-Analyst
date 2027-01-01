"""Pydantic schemas for persisted workflow events."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import EventType


class WorkflowEventResponse(BaseModel):
    """Ordered workflow event payload matching the shared SSE contract."""

    model_config = ConfigDict(from_attributes=True)

    event_id: UUID = Field(..., alias="id")
    sequence_number: int
    session_id: UUID
    type: EventType = Field(..., alias="event_type")
    timestamp: datetime = Field(..., alias="created_at")
    payload: dict[str, Any] = Field(..., alias="event_payload")
