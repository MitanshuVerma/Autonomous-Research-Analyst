"""Phase 2 tests: enums, state machine, DB integrity, event ordering, and session APIs."""

import subprocess
import sys
from collections.abc import AsyncGenerator
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.enums import (
    AggregateClaimStatus,
    ClaimType,
    EventType,
    EvidenceRelation,
    PassageType,
    SessionStatus,
    SourceAccessStatus,
    SourceType,
)
from app.core.errors import ConflictError
from app.db.base import Base
from app.db.models import (
    Claim,
    ClaimEvidence,
    FollowUpMessage,
    Report,
    ResearchPlan,
    ResearchSession,
    SearchRun,
    Source,
    SourcePassage,
    SubQuestion,
    WorkflowEvent,
)
from app.db.session import DatabaseManager, get_db_session
from app.main import create_app
from app.services.event_publisher import list_session_events, publish_event
from app.services.state_machine import (
    claim_workflow_run,
    request_session_cancellation,
    transition_session_status,
)


async def _create_sqlite_session_factory() -> tuple[async_sessionmaker[AsyncSession], object]:
    """Spin up an isolated in-memory SQLite async DB with FK enforcement enabled."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    return factory, engine


# --- Exact Enum Wire Contract ---


def test_shared_enums_match_frontend_contract_exactly() -> None:
    assert [s.value for s in SessionStatus] == [
        "draft",
        "planning",
        "awaiting_approval",
        "searching",
        "extracting",
        "verifying",
        "gap_searching",
        "generating_report",
        "completed",
        "failed",
        "cancelled",
    ]
    assert [r.value for r in EvidenceRelation] == [
        "supports",
        "contradicts",
        "mentions_only",
        "unrelated",
        "unclear",
    ]
    assert [s.value for s in AggregateClaimStatus] == [
        "supported",
        "contradicted",
        "unsupported",
        "disputed",
        "needs_review",
    ]
    assert [s.value for s in SourceAccessStatus] == [
        "metadata_only",
        "abstract_only",
        "full_text_accessible",
        "inaccessible",
    ]
    assert [p.value for p in PassageType] == ["full_text", "abstract", "snippet"]


# --- State Machine & Duplicate-Start Protection ---


def test_state_machine_allows_valid_lifecycle_and_rejects_illegal_transitions() -> None:
    session = ResearchSession(
        research_question="When is RAG preferable to fine-tuning?",
        status=SessionStatus.DRAFT,
        scope_config={},
    )

    with pytest.raises(ConflictError):
        transition_session_status(session, SessionStatus.SEARCHING)

    transition_session_status(session, SessionStatus.PLANNING)
    transition_session_status(session, SessionStatus.AWAITING_APPROVAL)
    run_id = claim_workflow_run(session)
    assert session.status == SessionStatus.SEARCHING
    assert session.active_run_id == run_id

    # Duplicate start must be rejected with ConflictError.
    with pytest.raises(ConflictError) as dup_exc:
        claim_workflow_run(session)
    assert dup_exc.value.code == "workflow_already_started"

    transition_session_status(session, SessionStatus.EXTRACTING)
    transition_session_status(session, SessionStatus.VERIFYING)
    transition_session_status(session, SessionStatus.GAP_SEARCHING)
    transition_session_status(session, SessionStatus.VERIFYING)
    transition_session_status(session, SessionStatus.GENERATING_REPORT)
    transition_session_status(session, SessionStatus.COMPLETED)
    assert session.completed_at is not None
    assert session.active_run_id is None

    # Terminal states cannot transition further.
    with pytest.raises(ConflictError):
        transition_session_status(session, SessionStatus.SEARCHING)


def test_cancellation_behavior_for_idle_active_and_terminal_sessions() -> None:
    idle = ResearchSession(
        research_question="How effective is hybrid retrieval?",
        status=SessionStatus.AWAITING_APPROVAL,
        scope_config={},
    )
    request_session_cancellation(idle)
    assert idle.status == SessionStatus.CANCELLED
    assert idle.cancel_requested_at is not None
    assert idle.completed_at is not None

    with pytest.raises(ConflictError):
        request_session_cancellation(idle)

    active = ResearchSession(
        research_question="How effective is hybrid retrieval?",
        status=SessionStatus.AWAITING_APPROVAL,
        scope_config={},
    )
    claim_workflow_run(active)
    request_session_cancellation(active)
    assert active.cancel_requested_at is not None
    assert active.status == SessionStatus.SEARCHING


# --- Session Create / Read / Cancel API ---


async def test_session_api_create_read_cancel_and_error_cases() -> None:
    factory, engine = await _create_sqlite_session_factory()
    app = create_app(Settings(_env_file=None, app_env="test"), manager=DatabaseManager())

    async def _override_db() -> AsyncGenerator[AsyncSession, None]:
        async with factory() as db_session:
            yield db_session

    app.dependency_overrides[get_db_session] = _override_db

    try:
        with TestClient(app) as client:
            # Create valid session
            create_resp = client.post(
                "/api/v1/sessions",
                json={
                    "research_question": (
                        "When is RAG preferable to fine-tuning for enterprise question answering?"
                    ),
                    "scope": {
                        "date_from": "2021-01-01",
                        "date_to": None,
                        "source_types": ["academic", "web"],
                        "max_sources": 25,
                        "max_gap_search_rounds": 2,
                    },
                },
            )
            assert create_resp.status_code == 201
            created = create_resp.json()
            session_id = created["id"]
            assert created["status"] == "draft"
            assert created["current_stage"] == "draft"
            assert created["scope_config"]["max_sources"] == 25
            assert created["completed_at"] is None

            # Reopen session via GET
            get_resp = client.get(f"/api/v1/sessions/{session_id}")
            assert get_resp.status_code == 200
            assert get_resp.json() == created

            # Invalid question (empty / too short) -> 422
            bad_q = client.post("/api/v1/sessions", json={"research_question": "   hi  "})
            assert bad_q.status_code == 422
            assert bad_q.json()["error"]["code"] == "validation_error"

            # Exceeding max gap search rounds -> 422
            bad_rounds = client.post(
                "/api/v1/sessions",
                json={
                    "research_question": "Valid research question on retrieval methods?",
                    "scope": {"max_gap_search_rounds": 3},
                },
            )
            assert bad_rounds.status_code == 422

            # Invalid date range -> 422
            bad_dates = client.post(
                "/api/v1/sessions",
                json={
                    "research_question": "Valid research question on retrieval methods?",
                    "scope": {"date_from": "2026-01-01", "date_to": "2025-01-01"},
                },
            )
            assert bad_dates.status_code == 422

            # Unknown session -> 404
            missing = client.get(f"/api/v1/sessions/{uuid4()}")
            assert missing.status_code == 404
            assert missing.json()["error"]["code"] == "not_found"

            # Cancel session -> 200 cancelled, then second cancel -> 409
            cancel_resp = client.post(f"/api/v1/sessions/{session_id}/cancel")
            assert cancel_resp.status_code == 200
            assert cancel_resp.json()["status"] == "cancelled"
            assert cancel_resp.json()["completed_at"] is not None

            cancel_again = client.post(f"/api/v1/sessions/{session_id}/cancel")
            assert cancel_again.status_code == 409
            assert cancel_again.json()["error"]["code"] == "session_not_cancellable"

        # Verify session.created event was persisted atomically with sequence 1
        async with factory() as db:
            events = await list_session_events(db, session_id=uuid_from_str(session_id))
            assert len(events) == 1
            assert events[0].sequence_number == 1
            assert events[0].event_type == EventType.SESSION_CREATED
    finally:
        await engine.dispose()


def uuid_from_str(value: str):
    from uuid import UUID

    return UUID(value)


# --- Foreign Keys, Same-Session Enforcement, Cascades & Constraints ---


async def test_database_rejects_cross_session_evidence_and_invalid_rounds() -> None:
    factory, engine = await _create_sqlite_session_factory()
    try:
        async with factory() as db:
            sess_a = ResearchSession(research_question="Session A question?", scope_config={})
            sess_b = ResearchSession(research_question="Session B question?", scope_config={})
            db.add_all([sess_a, sess_b])
            await db.flush()

            src_b = Source(
                session_id=sess_b.id,
                title="Paper B",
                authors=["Author B"],
                canonical_url="https://example.org/b",
                source_type=SourceType.PAPER,
                access_status=SourceAccessStatus.ABSTRACT_ONLY,
            )
            db.add(src_b)
            await db.flush()

            passage_b = SourcePassage(
                session_id=sess_b.id,
                source_id=src_b.id,
                passage_type=PassageType.ABSTRACT,
                text="Passage belonging to session B.",
            )
            claim_a = Claim(
                session_id=sess_a.id,
                claim_text="Claim belonging to session A.",
                claim_type=ClaimType.FINDING,
                aggregate_status=AggregateClaimStatus.NEEDS_REVIEW,
            )
            db.add_all([passage_b, claim_a])
            await db.flush()

            # Cross-session claim_evidence MUST fail composite FK constraint
            db.add(
                ClaimEvidence(
                    session_id=sess_a.id,
                    claim_id=claim_a.id,
                    passage_id=passage_b.id,
                    relation=EvidenceRelation.SUPPORTS,
                    rationale="Should be rejected by DB constraint.",
                )
            )
            with pytest.raises(IntegrityError):
                await db.commit()
            await db.rollback()

            # Orphan passage MUST fail FK constraint
            db.add(
                SourcePassage(
                    session_id=sess_a.id,
                    source_id=uuid4(),
                    passage_type=PassageType.SNIPPET,
                    text="Orphan passage.",
                )
            )
            with pytest.raises(IntegrityError):
                await db.commit()
            await db.rollback()

            # SearchRun round_number > 2 MUST fail CHECK constraint
            db.add(
                SearchRun(
                    session_id=sess_a.id,
                    provider="arxiv",
                    query="rag vs fine tuning",
                    round_number=3,
                )
            )
            with pytest.raises(IntegrityError):
                await db.commit()
            await db.rollback()
    finally:
        await engine.dispose()


async def test_session_deletion_cascades_all_child_records() -> None:
    factory, engine = await _create_sqlite_session_factory()
    try:
        async with factory() as db:
            session = ResearchSession(research_question="Cascade test question?", scope_config={})
            db.add(session)
            await db.flush()

            plan = ResearchPlan(session_id=session.id, version=1, plan_json={})
            db.add(plan)
            await db.flush()

            sq = SubQuestion(plan_id=plan.id, question="Sub?", display_order=0)
            src = Source(
                session_id=session.id,
                title="Paper",
                authors=[],
                canonical_url="https://example.org/paper",
            )
            db.add_all([sq, src])
            await db.flush()

            passage = SourcePassage(
                session_id=session.id,
                source_id=src.id,
                passage_type=PassageType.ABSTRACT,
                text="Some passage text.",
            )
            claim = Claim(
                session_id=session.id,
                sub_question_id=sq.id,
                claim_text="Atomic claim.",
            )
            db.add_all([passage, claim])
            await db.flush()

            db.add(
                ClaimEvidence(
                    session_id=session.id,
                    claim_id=claim.id,
                    passage_id=passage.id,
                    relation=EvidenceRelation.SUPPORTS,
                    rationale="Direct support.",
                )
            )
            db.add(Report(session_id=session.id, version=1, content_markdown="# Report"))
            db.add(FollowUpMessage(session_id=session.id, role="user", content="Follow-up?"))
            await publish_event(
                db, session_id=session.id, event_type=EventType.SESSION_CREATED, payload={}
            )
            await db.commit()

            await db.delete(session)
            await db.commit()

            for model in (
                ResearchPlan,
                SubQuestion,
                Source,
                SourcePassage,
                Claim,
                ClaimEvidence,
                Report,
                FollowUpMessage,
                WorkflowEvent,
            ):
                remaining = (await db.execute(select(model))).scalars().all()
                assert remaining == [], f"Expected cascade delete for {model.__tablename__}"
    finally:
        await engine.dispose()


# --- Event Ordering & Replay ---


async def test_workflow_events_assign_monotonic_sequence_and_redact_secrets() -> None:
    factory, engine = await _create_sqlite_session_factory()
    try:
        async with factory() as db:
            session = ResearchSession(research_question="Event ordering test?", scope_config={})
            db.add(session)
            await db.flush()

            e1 = await publish_event(
                db,
                session_id=session.id,
                event_type=EventType.SESSION_CREATED,
                payload={"stage": "draft"},
            )
            e2 = await publish_event(
                db,
                session_id=session.id,
                event_type=EventType.PLAN_GENERATED,
                payload={"api_key": "should-be-redacted", "sub_questions": 4},
            )
            e3 = await publish_event(
                db,
                session_id=session.id,
                event_type=EventType.PLAN_APPROVED,
                payload={"version": 1},
            )
            await db.commit()

            assert (e1.sequence_number, e2.sequence_number, e3.sequence_number) == (1, 2, 3)

            replayed = await list_session_events(db, session_id=session.id, after_sequence=1)
            assert [e.sequence_number for e in replayed] == [2, 3]
            assert replayed[0].event_payload["api_key"] == "[REDACTED]"
            assert replayed[0].event_payload["sub_questions"] == 4
    finally:
        await engine.dispose()


# --- Alembic Offline PostgreSQL SQL ---


def test_alembic_0002_generates_complete_postgres_schema_sql() -> None:
    backend_dir = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        cwd=backend_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"Alembic failed: {result.stderr}"
    sql = result.stdout

    expected_tables = [
        "research_sessions",
        "research_plans",
        "sub_questions",
        "workflow_events",
        "search_runs",
        "sources",
        "source_passages",
        "claims",
        "claim_evidence",
        "reports",
        "follow_up_messages",
    ]
    for table in expected_tables:
        assert f"CREATE TABLE {table}" in sql, f"Missing table {table} in Alembic SQL"

    assert "CREATE EXTENSION IF NOT EXISTS vector" in sql
    assert "JSONB" in sql
    assert "vector(768)" in sql.lower()
    assert "fk_claim_evidence_claim_session" in sql
    assert "fk_claim_evidence_passage_session" in sql
    assert "round_number >= 0 AND round_number <= 2" in sql
