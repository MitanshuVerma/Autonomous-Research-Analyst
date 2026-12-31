"""Async SQLAlchemy engine/session lifecycle manager and health checks."""

import logging
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError

logger = logging.getLogger("app.db")

DatabaseStatus = Literal["ok", "unconfigured", "unavailable"]
PgVectorStatus = Literal["ok", "missing", "unavailable", "unknown"]


@dataclass(frozen=True, slots=True)
class DatabaseHealth:
    """Result of probing database connectivity and pgvector availability."""

    database: DatabaseStatus
    pgvector: PgVectorStatus

    @property
    def is_healthy(self) -> bool:
        return self.database == "ok" and self.pgvector == "ok"


class DatabaseManager:
    """Owns the SQLAlchemy AsyncEngine and session factory for the app lifecycle."""

    def __init__(self) -> None:
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None

    @property
    def is_configured(self) -> bool:
        return self._engine is not None and self._session_factory is not None

    def configure(self, settings: Settings) -> None:
        """Initialize the async engine when DATABASE_URL is provided."""
        if not settings.database_url:
            logger.warning("database.unconfigured", extra={"reason": "DATABASE_URL not set"})
            self._engine = None
            self._session_factory = None
            return

        self._engine = create_async_engine(
            settings.database_url,
            echo=settings.db_echo,
            pool_pre_ping=True,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_timeout=settings.db_pool_timeout_seconds,
            connect_args={"timeout": settings.db_connect_timeout_seconds},
        )
        self._session_factory = async_sessionmaker(
            bind=self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        logger.info("database.engine_configured")

    async def dispose(self) -> None:
        """Dispose active database connection pool cleanly."""
        if self._engine is not None:
            await self._engine.dispose()
            logger.info("database.engine_disposed")
        self._engine = None
        self._session_factory = None

    async def session(self) -> AsyncGenerator[AsyncSession, None]:
        """Yield a managed AsyncSession, rolling back on unhandled errors."""
        if self._session_factory is None:
            raise ServiceUnavailableError(
                message="Database is not configured.",
                code="database_unconfigured",
            )
        async with self._session_factory() as db_session:
            try:
                yield db_session
            except Exception:
                await db_session.rollback()
                raise

    async def check_health(self) -> DatabaseHealth:
        """Run a lightweight database connectivity and pgvector extension probe."""
        if self._engine is None:
            return DatabaseHealth(database="unconfigured", pgvector="unknown")

        try:
            async with self._engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
                vector_row = await conn.execute(
                    text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
                )
                has_vector = vector_row.scalar() is not None
            return DatabaseHealth(
                database="ok",
                pgvector="ok" if has_vector else "missing",
            )
        except (SQLAlchemyError, OSError, TimeoutError) as exc:
            logger.warning(
                "database.health_check_failed",
                extra={"error_type": type(exc).__name__},
            )
            return DatabaseHealth(database="unavailable", pgvector="unavailable")


db_manager = DatabaseManager()


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency providing a request-scoped AsyncSession."""
    async for db_session in db_manager.session():
        yield db_session
