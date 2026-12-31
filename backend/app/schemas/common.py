"""Shared Pydantic schemas for API health and standard error envelopes."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Machine-readable error detail returned inside the standard error envelope."""

    code: str = Field(..., examples=["invalid_state_transition"])
    message: str = Field(..., examples=["The research plan must be approved before searching."])
    request_id: str = Field(..., examples=["550e8400-e29b-41d4-a716-446655440000"])


class ErrorResponse(BaseModel):
    """Standard API error envelope (sakarimplementation.md §3.5)."""

    error: ErrorDetail


class HealthResponse(BaseModel):
    """Health check response aligned with the shared frontend contract."""

    status: Literal["ok", "degraded", "error"]
    service: str
    version: str
    timestamp: datetime
    environment: str
    database: Literal["ok", "unconfigured", "unavailable"]
    pgvector: Literal["ok", "missing", "unavailable", "unknown"]
