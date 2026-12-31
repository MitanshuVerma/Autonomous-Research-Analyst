"""Minimal FastAPI entry point for Veritas Research backend (Phase 0)."""

from datetime import UTC, datetime
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from app import __version__

SERVICE_NAME = "veritas-research-backend"


class HealthResponse(BaseModel):
    """Health check response aligned with the shared frontend contract."""

    status: Literal["ok", "degraded", "error"]
    service: str
    version: str
    timestamp: datetime


app = FastAPI(
    title="Veritas Research API",
    version=__version__,
    description="Evidence-grounded AI research assistant backend.",
)


@app.get("/api/v1/health", response_model=HealthResponse, tags=["health"])
async def health_check() -> HealthResponse:
    """Return service liveness metadata."""
    return HealthResponse(
        status="ok",
        service=SERVICE_NAME,
        version=__version__,
        timestamp=datetime.now(UTC),
    )
