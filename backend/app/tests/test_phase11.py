"""Phase 11 tests: session-scoped follow-up Q&A, insufficient evidence, and Markdown export."""

from collections.abc import AsyncGenerator
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.enums import (
    AggregateClaimStatus,
    ClaimType,
    EvidenceRelation,
    PassageType,
    SourceAccessStatus,
    SourceType,
)
from app.db.base import Base
from app.db.models import Claim, ClaimEvidence, ResearchSession, Source, SourcePassage
from app.db.session import DatabaseManager, get_db_session
from app.main import create_app
from app.services.report_generation import generate_and_persist_report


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


async def test_follow_up_qa_isolation_contradiction_insufficient_and_export() -> None:
    factory, engine = await _make_db()
    try:
        async with factory() as db:
            session_a = ResearchSession(research_question="RAG vs fine-tuning?", scope_config={})
            session_b = ResearchSession(research_question="Quantum supremacy?", scope_config={})
            db.add_all([session_a, session_b])
            await db.flush()

            src = Source(
                session_id=session_a.id,
                title="RAG Comparison Study",
                authors=["Alice"],
                canonical_url="https://arxiv.org/abs/2312.05934",
                source_type=SourceType.PREPRINT,
                access_status=SourceAccessStatus.ABSTRACT_ONLY,
            )
            db.add(src)
            await db.flush()
            psg = SourcePassage(
                session_id=session_a.id,
                source_id=src.id,
                passage_type=PassageType.ABSTRACT,
                text="RAG reduces stale answers while still showing retrieval errors.",
            )
            db.add(psg)
            await db.flush()
            claim = Claim(
                session_id=session_a.id,
                claim_text="RAG eliminates hallucinations across enterprise models.",
                claim_type=ClaimType.COMPARISON,
                aggregate_status=AggregateClaimStatus.DISPUTED,
            )
            db.add(claim)
            await db.flush()
            db.add(
                ClaimEvidence(
                    session_id=session_a.id,
                    claim_id=claim.id,
                    passage_id=psg.id,
                    relation=EvidenceRelation.CONTRADICTS,
                    rationale="Errors remain.",
                )
            )
            await db.commit()

            await generate_and_persist_report(db, session_id=session_a.id)
            sa_id = session_a.id
            sb_id = session_b.id
            claim_id_str = str(claim.id)

        app = create_app(Settings(_env_file=None, app_env="test"), manager=DatabaseManager())

        async def _override_db() -> AsyncGenerator[AsyncSession, None]:
            async with factory() as db_session:
                yield db_session

        app.dependency_overrides[get_db_session] = _override_db

        with TestClient(app) as client:
            # Grounded follow-up preserves contradictory/disputed evidence
            r_ok = client.post(
                f"/api/v1/sessions/{sa_id}/follow-ups",
                json={"question": "Does RAG eliminate hallucinations in enterprise models?"},
            )
            assert r_ok.status_code == 200
            body_ok = r_ok.json()
            assert body_ok["insufficient_evidence"] is False
            assert body_ok["has_contradictory_evidence"] is True
            assert body_ok["used_new_search"] is False
            assert body_ok["citations"][0]["claim_id"] == claim_id_str

            # Out-of-scope follow-up returns explicit insufficient_evidence
            r_ins = client.post(
                f"/api/v1/sessions/{sa_id}/follow-ups",
                json={"question": "What happened to quantum stock prices in 2029?"},
            )
            assert r_ins.status_code == 200
            assert r_ins.json()["insufficient_evidence"] is True
            assert r_ins.json()["citations"] == []

            # Session isolation: session B cannot see session A's claims
            r_iso = client.post(
                f"/api/v1/sessions/{sb_id}/follow-ups",
                json={"question": "Does RAG eliminate hallucinations?"},
            )
            assert r_iso.status_code == 200
            assert r_iso.json()["insufficient_evidence"] is True

            # Markdown export returns valid Markdown with claim ID & attachment header
            r_md = client.get(f"/api/v1/sessions/{sa_id}/export.md")
            assert r_md.status_code == 200
            assert "text/markdown" in r_md.headers["content-type"]
            assert "attachment;" in r_md.headers["content-disposition"]
            assert claim_id_str in r_md.text
            assert "Abstract only" in r_md.text

            # 404 when no report exists yet / unknown session
            assert client.get(f"/api/v1/sessions/{sb_id}/export.md").status_code == 404
            assert client.get(f"/api/v1/sessions/{uuid4()}/export.md").status_code == 404
    finally:
        await engine.dispose()
