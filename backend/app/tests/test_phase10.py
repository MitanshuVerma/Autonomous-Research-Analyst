"""Phase 10 tests: workflow orchestration, cancellation, interruption recovery, and SSE replay."""

from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.enums import EventType, SessionStatus
from app.db.base import Base
from app.db.models import ResearchSession
from app.db.session import DatabaseManager, get_db_session
from app.main import create_app
from app.services.event_publisher import list_session_events, publish_event
from app.services.workflow import (
    WorkflowStageHooks,
    detect_interrupted_sessions,
    run_research_workflow,
)


async def _make_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    return factory, engine


async def test_workflow_runs_all_stages_and_streams_ordered_sse_with_resume() -> None:
    factory, engine = await _make_db()
    try:
        async with factory() as db:
            session = ResearchSession(
                research_question="RAG vs FT?",
                status=SessionStatus.AWAITING_APPROVAL,
                scope_config={},
            )
            db.add(session)
            await db.commit()

            async def _mark_search(s_db: AsyncSession, s: ResearchSession) -> None:
                await publish_event(
                    s_db,
                    session_id=s.id,
                    event_type=EventType.SEARCH_STARTED,
                    payload={"provider": "arxiv"},
                )
                await s_db.commit()

            result = await run_research_workflow(
                db,
                session_id=session.id,
                hooks=WorkflowStageHooks(search=_mark_search),
            )
            assert result.final_status == SessionStatus.COMPLETED
            assert result.stages_completed == [
                "searching",
                "extracting",
                "verifying",
                "gap_searching",
                "generating_report",
            ]
            session_id = session.id

        app = create_app(Settings(_env_file=None, app_env="test"), manager=DatabaseManager())

        async def _override_db() -> AsyncGenerator[AsyncSession, None]:
            async with factory() as db_session:
                yield db_session

        app.dependency_overrides[get_db_session] = _override_db

        with TestClient(app) as client:
            resp = client.get(f"/api/v1/sessions/{session_id}/events")
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers["content-type"]
            assert "event: search.started" in resp.text
            assert "event: session.completed" in resp.text
            assert "id: 1" in resp.text
            assert "id: 2" in resp.text

            # Resume after sequence 1 omits event 1.
            resumed = client.get(
                f"/api/v1/sessions/{session_id}/events",
                headers={"Last-Event-ID": "1"},
            )
            assert resumed.status_code == 200
            assert "event: search.started" not in resumed.text
            assert "event: session.completed" in resumed.text
            assert client.get(f"/api/v1/sessions/{uuid4()}/events").status_code == 404
    finally:
        await engine.dispose()


async def test_workflow_cancellation_and_failure_and_interruption_recovery() -> None:
    factory, engine = await _make_db()
    try:
        async with factory() as db:
            # 1. Cooperative cancellation between stages
            s_cancel = ResearchSession(
                research_question="Cancel me?",
                status=SessionStatus.AWAITING_APPROVAL,
                scope_config={},
            )
            # 2. Failure emits session.failed
            s_fail = ResearchSession(
                research_question="Fail me?",
                status=SessionStatus.AWAITING_APPROVAL,
                scope_config={},
            )
            # 3. Interrupted active session detected as stale
            s_stale = ResearchSession(
                research_question="Stuck?",
                status=SessionStatus.SEARCHING,
                active_run_id=uuid4(),
                scope_config={},
                updated_at=datetime.now(UTC) - timedelta(hours=1),
            )
            db.add_all([s_cancel, s_fail, s_stale])
            await db.commit()
            stale_id = s_stale.id

            async def _request_cancel(s_db: AsyncSession, s: ResearchSession) -> None:
                s.cancel_requested_at = datetime.now(UTC)
                await s_db.commit()

            res_cancel = await run_research_workflow(
                db,
                session_id=s_cancel.id,
                hooks=WorkflowStageHooks(search=_request_cancel),
            )
            assert res_cancel.final_status == SessionStatus.CANCELLED
            assert res_cancel.stages_completed == ["searching"]

            async def _boom(_s_db: AsyncSession, _s: ResearchSession) -> None:
                raise RuntimeError("boom")

            res_fail = await run_research_workflow(
                db,
                session_id=s_fail.id,
                hooks=WorkflowStageHooks(extract=_boom),
            )
            assert res_fail.final_status == SessionStatus.FAILED
            fail_events = await list_session_events(db, session_id=s_fail.id)
            assert fail_events[-1].event_type == EventType.SESSION_FAILED

            marked = await detect_interrupted_sessions(db, stale_after_seconds=600)
            assert stale_id in marked
    finally:
        await engine.dispose()
