"""FastAPI application factory for Veritas Research backend."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes.claims import router as claims_router
from app.api.routes.events import router as events_router
from app.api.routes.follow_ups import router as follow_ups_router
from app.api.routes.health import router as health_router
from app.api.routes.plans import router as plans_router
from app.api.routes.reports import router as reports_router
from app.api.routes.sessions import router as sessions_router
from app.api.routes.sources import router as sources_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import RequestContextMiddleware, configure_logging
from app.db.session import DatabaseManager, db_manager

API_V1_PREFIX = "/api/v1"

logger = logging.getLogger("app.main")


def create_app(
    settings: Settings | None = None,
    *,
    manager: DatabaseManager = db_manager,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
        manager.configure(resolved_settings)
        if manager.is_configured:
            probe = await manager.check_health()
            logger.info(
                "startup.database_probe",
                extra={"database": probe.database, "pgvector": probe.pgvector},
            )
        logger.info("startup.complete", extra={"app_env": resolved_settings.app_env})
        try:
            yield
        finally:
            await manager.dispose()
            logger.info("shutdown.complete")

    application = FastAPI(
        title="Veritas Research API",
        version=__version__,
        description="Evidence-grounded AI research assistant backend.",
        lifespan=lifespan,
    )

    # Store active config on app state for inspection and testing.
    application.state.settings = resolved_settings
    application.state.db_manager = manager

    # Middleware order: added last runs outermost (CORS wraps RequestContextMiddleware).
    application.add_middleware(RequestContextMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "Accept", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    register_exception_handlers(application)

    api_v1 = APIRouter(prefix=API_V1_PREFIX)
    api_v1.include_router(health_router)
    api_v1.include_router(sessions_router)
    api_v1.include_router(plans_router)
    api_v1.include_router(sources_router)
    api_v1.include_router(claims_router)
    api_v1.include_router(reports_router)
    api_v1.include_router(events_router)
    api_v1.include_router(follow_ups_router)
    application.include_router(api_v1)

    return application


app = create_app()
