"""Phase 7 tests: verification status matrix, quote validation, conflicts, and claims detail API."""

import json
from collections.abc import AsyncGenerator
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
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
from app.providers.llm import LLMProvider, LLMResponse
from app.services.event_publisher import list_session_events
from app.services.verification import (
    compute_aggregate_status,
    validate_exact_quote,
    verify_claim,
)


class _StubVerifierLLM(LLMProvider):
    def __init__(self, responses: list[str | Exception]) -> None:
        self._responses = list(responses)

    @property
    def model_name(self) -> str:
        return "gemini-verify-test"

    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.2,
    ) -> LLMResponse:
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return LLMResponse(text=item, model_name=self.model_name)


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


def test_deterministic_aggregate_status_matrix() -> None:
    assert compute_aggregate_status([])[0] == AggregateClaimStatus.NEEDS_REVIEW
    assert (
        compute_aggregate_status([EvidenceRelation.SUPPORTS], verification_failed=True)[0]
        == AggregateClaimStatus.NEEDS_REVIEW
    )
    assert (
        compute_aggregate_status([EvidenceRelation.SUPPORTS])[0]
        == AggregateClaimStatus.SUPPORTED
    )
    assert (
        compute_aggregate_status([EvidenceRelation.CONTRADICTS])[0]
        == AggregateClaimStatus.CONTRADICTED
    )
    assert (
        compute_aggregate_status([EvidenceRelation.SUPPORTS, EvidenceRelation.CONTRADICTS])[0]
        == AggregateClaimStatus.DISPUTED
    )
    assert (
        compute_aggregate_status([EvidenceRelation.MENTIONS_ONLY, EvidenceRelation.UNRELATED])[0]
        == AggregateClaimStatus.UNSUPPORTED
    )
    assert (
        compute_aggregate_status([EvidenceRelation.UNCLEAR])[0]
        == AggregateClaimStatus.NEEDS_REVIEW
    )


def test_exact_quote_validation_rejects_mismatched_span() -> None:
    passage = "RAG updates knowledge by refreshing the external document index."
    assert validate_exact_quote("refreshing the external document index", passage) == (
        "refreshing the external document index",
        True,
    )
    assert validate_exact_quote("fabricated quote not in passage", passage) == (None, False)
    assert validate_exact_quote(None, passage) == (None, False)


async def test_verify_claim_preserves_conflict_omits_bad_quote_and_serves_detail_api() -> None:
    factory, engine = await _make_db()
    try:
        async with factory() as db:
            session_a = ResearchSession(research_question="RAG vs fine-tuning?", scope_config={})
            session_b = ResearchSession(research_question="Other session?", scope_config={})
            db.add_all([session_a, session_b])
            await db.flush()

            src_full = Source(
                session_id=session_a.id,
                title="RAG Full Paper",
                authors=["Patrick Lewis"],
                canonical_url="https://arxiv.org/abs/2005.11401",
                source_type=SourceType.PAPER,
                access_status=SourceAccessStatus.FULL_TEXT_ACCESSIBLE,
                provider_metadata={"providers": ["arxiv"]},
            )
            src_abs = Source(
                session_id=session_a.id,
                title="Abstract Study",
                authors=["Oded Ovadia"],
                canonical_url="https://arxiv.org/abs/2312.05934",
                source_type=SourceType.PREPRINT,
                access_status=SourceAccessStatus.ABSTRACT_ONLY,
                provider_metadata={"providers": ["arxiv"]},
            )
            db.add_all([src_full, src_abs])
            await db.flush()

            p1 = SourcePassage(
                session_id=session_a.id,
                source_id=src_full.id,
                passage_type=PassageType.FULL_TEXT,
                text="RAG generates more factual language than parametric baselines.",
                page_number=5,
                section_title="Results",
            )
            p2 = SourcePassage(
                session_id=session_a.id,
                source_id=src_abs.id,
                passage_type=PassageType.ABSTRACT,
                text="Systems still exhibit errors when retrieved passages are incomplete.",
            )
            db.add_all([p1, p2])
            await db.flush()

            claim = Claim(
                session_id=session_a.id,
                claim_text="RAG eliminates hallucinations across all enterprise domains.",
                claim_type=ClaimType.COMPARISON,
                aggregate_status=AggregateClaimStatus.NEEDS_REVIEW,
                qualifications=[],
            )
            db.add(claim)
            await db.flush()

            # Initial extraction links (unverified)
            db.add_all(
                [
                    ClaimEvidence(
                        session_id=session_a.id,
                        claim_id=claim.id,
                        passage_id=p1.id,
                        relation=EvidenceRelation.UNCLEAR,
                        rationale="Pending verification.",
                        prompt_version="claim_extraction.v1",
                    ),
                    ClaimEvidence(
                        session_id=session_a.id,
                        claim_id=claim.id,
                        passage_id=p2.id,
                        relation=EvidenceRelation.UNCLEAR,
                        rationale="Pending verification.",
                        prompt_version="claim_extraction.v1",
                    ),
                ]
            )
            await db.commit()

            # Cross-session verification attempt must fail cleanly
            with pytest.raises(ValidationAppError) as exc:
                await verify_claim(
                    db,
                    claim_id=claim.id,
                    session_id=session_b.id,
                    llm_provider=_StubVerifierLLM([]),
                )
            assert exc.value.code == "cross_session_reference"

            stub = _StubVerifierLLM(
                [
                    json.dumps(
                        {
                            "relation": "supports",
                            "rationale": "Reports improved factuality over baseline.",
                            "exact_quote": "more factual language",
                        }
                    ),
                    json.dumps(
                        {
                            "relation": "contradicts",
                            "rationale": "Residual errors remain under incomplete retrieval.",
                            "exact_quote": "HALLUCINATED QUOTE NOT IN PASSAGE",
                        }
                    ),
                ]
            )

            result = await verify_claim(db, claim_id=claim.id, llm_provider=stub)
            assert result.aggregate_status == AggregateClaimStatus.DISPUTED
            assert result.verified_count == 2
            assert result.failed_count == 0

            # DB preserves history (2 extraction rows + 2 verification rows = 4)
            all_rows = (
                await db.execute(select(ClaimEvidence).where(ClaimEvidence.claim_id == claim.id))
            ).scalars().all()
            assert len(all_rows) == 4

            events = await list_session_events(db, session_id=session_a.id)
            assert [e.event_type for e in events] == [EventType.CLAIM_VERIFIED]
            claim_id = claim.id

        app = create_app(Settings(_env_file=None, app_env="test"), manager=DatabaseManager())

        async def _override_db() -> AsyncGenerator[AsyncSession, None]:
            async with factory() as db_session:
                yield db_session

        app.dependency_overrides[get_db_session] = _override_db

        with TestClient(app) as client:
            resp = client.get(f"/api/v1/claims/{claim_id}")
            assert resp.status_code == 200
            body = resp.json()
            assert body["aggregate_status"] == "disputed"
            assert len(body["evidence"]) == 2

            by_relation = {item["relation"]: item for item in body["evidence"]}
            assert by_relation["supports"]["span_validated"] is True
            assert by_relation["supports"]["evidence_span"] == "more factual language"
            # Invalid quote MUST be omitted.
            assert by_relation["contradicts"]["span_validated"] is False
            assert by_relation["contradicts"]["evidence_span"] is None
            # Abstract-only caveat preserved.
            assert "abstract" in by_relation["contradicts"]["rationale"].lower()

            # History endpoint returns all 4 records.
            hist = client.get(f"/api/v1/claims/{claim_id}", params={"include_history": "true"})
            assert hist.status_code == 200
            assert len(hist.json()["evidence"]) == 4

            assert client.get(f"/api/v1/claims/{uuid4()}").status_code == 404
    finally:
        await engine.dispose()


async def test_verifier_failure_marks_claim_needs_review() -> None:
    factory, engine = await _make_db()
    try:
        async with factory() as db:
            session = ResearchSession(research_question="Test?", scope_config={})
            db.add(session)
            await db.flush()
            src = Source(
                session_id=session.id,
                title="Test Source",
                authors=[],
                canonical_url="https://example.org/test",
                source_type=SourceType.PAPER,
                access_status=SourceAccessStatus.FULL_TEXT_ACCESSIBLE,
            )
            db.add(src)
            await db.flush()
            passage = SourcePassage(
                session_id=session.id,
                source_id=src.id,
                passage_type=PassageType.FULL_TEXT,
                text="Some source sentence.",
            )
            db.add(passage)
            await db.flush()
            claim = Claim(
                session_id=session.id,
                claim_text="Some claim statement to verify.",
                claim_type=ClaimType.FINDING,
                aggregate_status=AggregateClaimStatus.NEEDS_REVIEW,
            )
            db.add(claim)
            await db.flush()
            db.add(
                ClaimEvidence(
                    session_id=session.id,
                    claim_id=claim.id,
                    passage_id=passage.id,
                    relation=EvidenceRelation.UNCLEAR,
                    rationale="Pending.",
                )
            )
            await db.commit()

            result = await verify_claim(
                db,
                claim_id=claim.id,
                llm_provider=_StubVerifierLLM([RuntimeError("provider timeout")]),
            )
            assert result.aggregate_status == AggregateClaimStatus.NEEDS_REVIEW
            assert result.failed_count == 1
    finally:
        await engine.dispose()
