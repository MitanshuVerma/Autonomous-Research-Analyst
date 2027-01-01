"""Phase 9 tests: report generation, ID validation, versioning, markdown sync, and report API."""

from collections.abc import AsyncGenerator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.enums import (
    AggregateClaimStatus,
    ClaimType,
    EventType,
    EvidenceRelation,
    PassageType,
    SourceAccessStatus,
    SourceType,
)
from app.core.errors import ValidationAppError
from app.db.base import Base
from app.db.models import Claim, ClaimEvidence, ResearchSession, Source, SourcePassage
from app.db.session import DatabaseManager, get_db_session
from app.main import create_app
from app.schemas.report import ReportBlockSchema, ReportSectionSchema
from app.services.event_publisher import list_session_events
from app.services.report_generation import (
    generate_and_persist_report,
    validate_report_references,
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


def test_validate_report_references_rejects_missing_or_wrong_session_ids() -> None:
    real_claim = uuid4()
    other_claim = uuid4()
    real_source = uuid4()

    with pytest.raises(ValidationAppError) as missing_exc:
        validate_report_references(
            [
                ReportSectionSchema(
                    id="s1",
                    kind="findings",
                    title="Findings",
                    blocks=[ReportBlockSchema(id="b1", block_type="claim", text="Claim text")],
                )
            ],
            allowed_claim_ids={real_claim},
            allowed_source_ids={real_source},
        )
    assert missing_exc.value.code == "missing_claim_id"

    with pytest.raises(ValidationAppError) as wrong_exc:
        validate_report_references(
            [
                ReportSectionSchema(
                    id="s1",
                    kind="findings",
                    title="Findings",
                    blocks=[
                        ReportBlockSchema(
                            id="b1",
                            block_type="claim",
                            text="Claim text",
                            claim_id=other_claim,
                        )
                    ],
                )
            ],
            allowed_claim_ids={real_claim},
            allowed_source_ids={real_source},
        )
    assert wrong_exc.value.code == "invalid_report_claim_id"


async def test_generate_versioned_report_preserves_statuses_and_serves_api() -> None:
    factory, engine = await _make_db()
    try:
        async with factory() as db:
            session = ResearchSession(
                research_question="When is RAG preferable to fine-tuning?", scope_config={}
            )
            db.add(session)
            await db.flush()

            src = Source(
                session_id=session.id,
                title="RAG Paper",
                authors=["Patrick Lewis"],
                canonical_url="https://arxiv.org/abs/2005.11401",
                source_type=SourceType.PAPER,
                access_status=SourceAccessStatus.ABSTRACT_ONLY,
            )
            db.add(src)
            await db.flush()

            psg = SourcePassage(
                session_id=session.id,
                source_id=src.id,
                passage_type=PassageType.ABSTRACT,
                text="RAG updates via external index.",
            )
            db.add(psg)
            await db.flush()

            claim_dis = Claim(
                session_id=session.id,
                claim_text="RAG eliminates hallucinations.",
                claim_type=ClaimType.COMPARISON,
                aggregate_status=AggregateClaimStatus.DISPUTED,
                qualifications=["Conflicting findings"],
            )
            claim_uns = Claim(
                session_id=session.id,
                claim_text="RAG cuts spend by 47%.",
                claim_type=ClaimType.FINDING,
                aggregate_status=AggregateClaimStatus.UNSUPPORTED,
            )
            db.add_all([claim_dis, claim_uns])
            await db.flush()
            db.add(
                ClaimEvidence(
                    session_id=session.id,
                    claim_id=claim_dis.id,
                    passage_id=psg.id,
                    relation=EvidenceRelation.SUPPORTS,
                    rationale="Partial support.",
                )
            )
            await db.commit()

            r1 = await generate_and_persist_report(db, session_id=session.id)
            r2 = await generate_and_persist_report(db, session_id=session.id)
            assert r1.version == 1
            assert r2.version == 2
            assert str(claim_dis.id) in r2.markdown_fallback
            assert "Abstract only" in r2.markdown_fallback

            events = await list_session_events(db, session_id=session.id)
            assert [e.event_type for e in events] == [
                EventType.REPORT_GENERATED,
                EventType.REPORT_GENERATED,
            ]
            session_id = session.id
            claim_dis_id = str(claim_dis.id)

        app = create_app(Settings(_env_file=None, app_env="test"), manager=DatabaseManager())

        async def _override_db() -> AsyncGenerator[AsyncSession, None]:
            async with factory() as db_session:
                yield db_session

        app.dependency_overrides[get_db_session] = _override_db

        with TestClient(app) as client:
            resp = client.get(f"/api/v1/sessions/{session_id}/report")
            assert resp.status_code == 200
            body = resp.json()
            assert body["version"] == 2
            assert any(
                b.get("claim_id") == claim_dis_id and b.get("claim_status") == "disputed"
                for sec in body["sections"]
                for b in sec["blocks"]
            )
            assert client.get(f"/api/v1/sessions/{uuid4()}/report").status_code == 404
    finally:
        await engine.dispose()
