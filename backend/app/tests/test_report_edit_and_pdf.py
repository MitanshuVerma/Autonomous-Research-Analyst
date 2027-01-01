"""Tests for Gemini-powered report editing and downloadable PDF export."""

import json
from datetime import date
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.enums import (
    AggregateClaimStatus,
    ClaimType,
    EvidenceRelation,
    PassageType,
    SessionStatus,
    SourceAccessStatus,
    SourceType,
)
from app.db.base import Base
from app.db.models.evidence import Claim, ClaimEvidence, Source, SourcePassage
from app.db.models.session import ResearchPlan, ResearchSession, SubQuestion
from app.db.session import get_db_session
from app.main import app
from app.providers.llm import LLMProvider, LLMResponse
from app.services.pdf_export import render_report_pdf
from app.services.report_edit import edit_report_with_ai
from app.services.report_generation import generate_and_persist_report


class _FakeReportEditorLLM(LLMProvider):
    def __init__(self, claim_id: str, source_id: str) -> None:
        self._claim_id = claim_id
        self._source_id = source_id

    @property
    def model_name(self) -> str:
        return "gemini-test-editor"

    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict | None = None,
        temperature: float = 0.2,
    ) -> LLMResponse:
        assert "Make the report more concise" in user_prompt
        payload = {
            "title": "Concise Transformers Brief",
            "edit_summary": "Shortened the executive summary and added a key takeaway paragraph.",
            "sections": [
                {
                    "kind": "executive_summary",
                    "title": "Executive summary",
                    "blocks": [
                        {
                            "block_type": "claim",
                            "text": "Self-attention replaces recurrence for sequence modeling.",
                            "claim_id": self._claim_id,
                            "source_ids": [self._source_id, "00000000-0000-0000-0000-999999999999"],
                        },
                        {
                            "block_type": "claim",
                            "text": "Added synthesis takeaway without a real claim ID.",
                            "claim_id": "not-a-valid-uuid",
                            "source_ids": [self._source_id],
                        },
                    ],
                },
                {
                    "kind": "conclusion",
                    "title": "Key takeaways",
                    "blocks": [
                        {
                            "block_type": "paragraph",
                            "text": "Transformers enable parallel training across long contexts.",
                            "claim_id": None,
                            "source_ids": [self._source_id],
                        }
                    ],
                },
            ],
        }
        return LLMResponse(text=json.dumps(payload), model_name=self.model_name)


@pytest.mark.asyncio
async def test_edit_report_with_ai_versions_and_sanitizes_ids() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as db:
        session = ResearchSession(
            research_question="How do transformers work?",
            status=SessionStatus.COMPLETED,
            current_stage="completed",
        )
        db.add(session)
        await db.flush()

        plan = ResearchPlan(session_id=session.id, version=1)
        db.add(plan)
        await db.flush()

        sq = SubQuestion(
            plan_id=plan.id,
            question="What is self-attention?",
            display_order=1,
            search_queries=["transformer self attention"],
        )
        db.add(sq)
        await db.flush()

        source = Source(
            session_id=session.id,
            title="Attention Is All You Need",
            authors=["Vaswani et al."],
            publication_date=date(2017, 6, 12),
            canonical_url="https://arxiv.org/abs/1706.03762",
            source_type=SourceType.PREPRINT,
            access_status=SourceAccessStatus.FULL_TEXT_ACCESSIBLE,
        )
        db.add(source)
        await db.flush()

        passage = SourcePassage(
            session_id=session.id,
            source_id=source.id,
            passage_type=PassageType.FULL_TEXT,
            text="The Transformer relies entirely on self-attention.",
            content_hash=str(uuid4()),
        )
        db.add(passage)
        await db.flush()

        claim = Claim(
            session_id=session.id,
            sub_question_id=sq.id,
            claim_text="Transformers rely entirely on self-attention.",
            claim_type=ClaimType.FINDING,
            aggregate_status=AggregateClaimStatus.SUPPORTED,
        )
        db.add(claim)
        await db.flush()

        db.add(
            ClaimEvidence(
                session_id=session.id,
                claim_id=claim.id,
                passage_id=passage.id,
                relation=EvidenceRelation.SUPPORTS,
                evidence_span="The Transformer relies entirely on self-attention.",
                rationale="Direct match.",
            )
        )
        await db.commit()

        v1 = await generate_and_persist_report(db, session_id=session.id)
        assert v1.version == 1

        edited = await edit_report_with_ai(
            db,
            session_id=session.id,
            instruction="Make the report more concise and add key takeaways.",
            llm_provider=_FakeReportEditorLLM(str(claim.id), str(source.id)),
        )

        assert edited.report.version == 2
        assert edited.report.title == "Concise Transformers Brief"
        assert "key takeaway" in edited.edit_summary.lower()
        assert len(edited.report.sections) == 2

        first_blk = edited.report.sections[0].blocks[0]
        assert first_blk.block_type == "claim"
        assert first_blk.claim_id == claim.id
        assert first_blk.source_ids == [source.id]  # invalid source dropped

        second_blk = edited.report.sections[0].blocks[1]
        assert second_blk.block_type == "paragraph"  # invalid claim_id downgraded safely
        assert second_blk.claim_id is None

        # PDF export renders valid PDF bytes directly without status tags
        pdf_bytes = render_report_pdf(edited.report)
        assert pdf_bytes.startswith(b"%PDF-")
        assert len(pdf_bytes) > 1000
        import io

        from pypdf import PdfReader

        extracted_pdf_text = "\n".join(
            page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf_bytes)).pages
        )
        assert "[SUPPORTED]" not in extracted_pdf_text
        assert "Self-attention replaces recurrence" in extracted_pdf_text

        # HTTP export.pdf route returns application/pdf
        async def _override_db():
            yield db

        app.dependency_overrides[get_db_session] = _override_db
        try:
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as client:
                resp = await client.get(f"/api/v1/sessions/{session.id}/export.pdf")
            assert resp.status_code == 200
            assert resp.headers["content-type"] == "application/pdf"
            assert resp.content.startswith(b"%PDF-")
            assert f"veritas-report-{session.id}.pdf" in resp.headers["content-disposition"]
        finally:
            app.dependency_overrides.clear()

    await engine.dispose()
