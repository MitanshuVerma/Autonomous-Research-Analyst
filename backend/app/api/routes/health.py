"""Health check endpoint verifying API liveness, database, and pgvector status."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, Response, status

from app import __version__
from app.core.config import Settings, get_settings
from app.db.session import DatabaseManager, db_manager
from app.schemas.common import HealthResponse

SERVICE_NAME = "veritas-research-backend"

router = APIRouter(tags=["health"])


def get_app_settings(request: Request) -> Settings:
    """Return the active Settings instance attached to the FastAPI app."""
    return getattr(request.app.state, "settings", None) or get_settings()


def get_db_manager(request: Request) -> DatabaseManager:
    """Dependency returning the active application DatabaseManager."""
    return getattr(request.app.state, "db_manager", None) or db_manager


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": HealthResponse,
            "description": "Database is unavailable or pgvector extension is missing.",
        }
    },
)
async def health_check(
    response: Response,
    settings: Settings = Depends(get_app_settings),
    manager: DatabaseManager = Depends(get_db_manager),
) -> HealthResponse:
    """Return API liveness along with PostgreSQL and pgvector readiness.

    - Returns 200 with status='ok' when database and pgvector are reachable.
    - Returns 200 with status='degraded' when DATABASE_URL is not configured yet.
    - Returns 503 when DATABASE_URL is configured but unreachable or pgvector is missing.
    """
    db_health = await manager.check_health()

    if db_health.is_healthy:
        overall_status = "ok"
        response.status_code = status.HTTP_200_OK
    elif db_health.database == "unconfigured":
        overall_status = "degraded"
        response.status_code = status.HTTP_200_OK
    elif db_health.database == "ok" and db_health.pgvector == "missing":
        overall_status = "degraded"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        overall_status = "error"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status=overall_status,
        service=SERVICE_NAME,
        version=__version__,
        timestamp=datetime.now(UTC),
        environment=settings.app_env,
        database=db_health.database,
        pgvector=db_health.pgvector,
    )
