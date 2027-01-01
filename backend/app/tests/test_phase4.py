"""Phase 4 tests: provider adapters, normalization, deduplication, orchestration, and API."""

from collections.abc import AsyncGenerator
from datetime import date
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.enums import (
    EventType,
    SearchRunStatus,
    SessionStatus,
    SourceAccessStatus,
    SourceType,
)
from app.core.errors import ConflictError, ValidationAppError
from app.db.base import Base
from app.db.models import ResearchPlan, ResearchSession, SubQuestion
from app.db.session import DatabaseManager, get_db_session
from app.main import create_app
from app.providers.arxiv import ArxivSearchProvider
from app.providers.base import ProviderError, SearchProvider, SearchResult
from app.providers.openalex import OpenAlexSearchProvider
from app.providers.semantic_scholar import SemanticScholarSearchProvider
from app.providers.web_search import TavilySearchProvider
from app.services.event_publisher import list_session_events
from app.services.normalization import (
    canonicalize_url,
    deduplicate_results,
    normalize_arxiv_id,
    normalize_doi,
    titles_match_conservatively,
)
from app.services.search import (
    build_configured_search_providers,
    list_session_search_runs,
    run_search_round,
)

_ARXIV_SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2401.12345v2</id>
    <title>Retrieval-Augmented Generation vs Fine-Tuning for Enterprise QA</title>
    <summary>We evaluate RAG and fine-tuning across dynamic enterprise corpora.</summary>
    <published>2024-01-22T12:00:00Z</published>
    <author><name>Alice Smith</name></author>
    <author><name>Bob Jones</name></author>
    <arxiv:doi>10.1000/RAG.2024</arxiv:doi>
    <link title="pdf" type="application/pdf" href="https://arxiv.org/pdf/2401.12345v2.pdf"/>
    <category term="cs.CL"/>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2401.99999v1</id>
    <title>   </title>
    <summary>Malformed entry without title should be skipped.</summary>
  </entry>
</feed>
"""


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


class _StubSearchProvider(SearchProvider):
    def __init__(
        self,
        name: str,
        category: str,
        *,
        results: list[SearchResult] | None = None,
        error: Exception | None = None,
    ) -> None:
        self._name = name
        self._category = category
        self._results = results or []
        self._error = error
        self.calls: list[tuple[str, int]] = []

    @property
    def name(self) -> str:
        return self._name

    @property
    def source_category(self) -> str:
        return self._category

    async def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        self.calls.append((query, limit))
        if self._error is not None:
            raise self._error
        return list(self._results[:limit])


# --- Adapter Mapping & Failure Handling ---


async def test_arxiv_adapter_maps_xml_skips_malformed_and_blocks_dtd() -> None:
    def _ok(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=_ARXIV_SAMPLE_XML)

    async with httpx.AsyncClient(transport=httpx.MockTransport(_ok)) as client:
        provider = ArxivSearchProvider(client=client, retry_attempts=0)
        results = await provider.search("RAG vs fine-tuning", limit=5)

    assert len(results) == 1
    item = results[0]
    assert item.arxiv_id == "2401.12345"
    assert item.doi == "10.1000/rag.2024"
    assert item.canonical_url == "https://arxiv.org/abs/2401.12345"
    assert item.publication_date == date(2024, 1, 22)
    assert item.access_status == SourceAccessStatus.FULL_TEXT_ACCESSIBLE
    assert item.source_type == SourceType.PREPRINT
    assert item.raw_metadata["raw_id"] == "http://arxiv.org/abs/2401.12345v2"

    # Malformed XML & unsafe DTD must raise ProviderError.
    def _bad_xml(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<feed><unclosed>")

    def _dtd_xml(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<!DOCTYPE feed [<!ENTITY x 'y'>]><feed/>")

    async with httpx.AsyncClient(transport=httpx.MockTransport(_bad_xml)) as client:
        with pytest.raises(ProviderError) as exc:
            await ArxivSearchProvider(client=client, retry_attempts=0).search("q")
        assert exc.value.code == "malformed_response"

    async with httpx.AsyncClient(transport=httpx.MockTransport(_dtd_xml)) as client:
        with pytest.raises(ProviderError) as exc:
            await ArxivSearchProvider(client=client, retry_attempts=0).search("q")
        assert exc.value.code == "unsafe_xml"


async def test_semantic_scholar_adapter_preserves_year_without_fabricating_date() -> None:
    payload = {
        "data": [
            {
                "paperId": "s2-abc",
                "title": "Fine-Tuning vs Retrieval in Practice",
                "authors": [{"name": "Alice Smith"}],
                "abstract": "Empirical study comparing retrieval and fine-tuning.",
                "year": 2024,
                "publicationDate": None,
                "venue": "ACL",
                "externalIds": {"DOI": "https://doi.org/10.1000/RAG.2024", "ArXiv": "2401.12345v1"},
                "url": "https://www.semanticscholar.org/paper/s2-abc",
                "openAccessPdf": None,
            },
            {"title": None},
            "not-a-dict",
        ]
    }

    def _ok(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    async with httpx.AsyncClient(transport=httpx.MockTransport(_ok)) as client:
        provider = SemanticScholarSearchProvider(client=client, retry_attempts=0)
        results = await provider.search("RAG fine-tuning")

    assert len(results) == 1
    assert results[0].publication_date is None
    assert results[0].raw_metadata["year"] == 2024
    assert results[0].doi == "10.1000/rag.2024"
    assert results[0].arxiv_id == "2401.12345"
    assert results[0].access_status == SourceAccessStatus.ABSTRACT_ONLY


async def test_tavily_adapter_rate_limit_timeout_and_key_safety() -> None:
    calls = {"count": 0}

    def _rate_limited(_req: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(429, text="rate limit tvly-secret-key")

    async with httpx.AsyncClient(transport=httpx.MockTransport(_rate_limited)) as client:
        provider = TavilySearchProvider(
            api_key="tvly-secret-key",
            client=client,
            retry_attempts=1,
            backoff_base_seconds=0.0,
        )
        with pytest.raises(ProviderError) as exc:
            await provider.search("RAG benchmarks")
        assert exc.value.is_rate_limited is True
        assert exc.value.code == "rate_limited"
        assert "tvly-secret-key" not in exc.value.message
        assert calls["count"] == 2

    def _timeout(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    async with httpx.AsyncClient(transport=httpx.MockTransport(_timeout)) as client:
        provider = TavilySearchProvider(
            api_key="tvly-secret-key",
            client=client,
            retry_attempts=0,
        )
        with pytest.raises(ProviderError) as exc:
            await provider.search("RAG benchmarks")
        assert exc.value.code == "timeout"

    # Unconfigured Semantic Scholar & Tavily keys skip cleanly; OpenAlex works keyless.
    providers, skipped = build_configured_search_providers(
        Settings(_env_file=None, tavily_api_key=None, semantic_scholar_api_key=None)
    )
    assert [p.name for p in providers] == ["arxiv", "openalex"]
    assert skipped == ["semantic_scholar:api_key_missing", "tavily:api_key_missing"]


@pytest.mark.asyncio
async def test_openalex_adapter_reconstructs_abstract_and_maps_fields() -> None:
    sample_payload = {
        "results": [
            {
                "id": "https://openalex.org/W2626778328",
                "doi": "https://doi.org/10.48550/arXiv.1706.03762",
                "display_name": "Attention Is All You Need",
                "publication_year": 2017,
                "publication_date": "2017-06-12",
                "type": "preprint",
                "ids": {"arxiv": "https://arxiv.org/abs/1706.03762"},
                "authorships": [
                    {"author": {"display_name": "Ashish Vaswani"}},
                    {"author": {"display_name": "Noam Shazeer"}},
                ],
                "primary_location": {
                    "landing_page_url": "https://arxiv.org/abs/1706.03762",
                    "pdf_url": "https://arxiv.org/pdf/1706.03762.pdf",
                    "source": {"display_name": "arXiv"},
                },
                "best_oa_location": {
                    "landing_page_url": "https://arxiv.org/abs/1706.03762",
                    "pdf_url": "https://arxiv.org/pdf/1706.03762.pdf",
                },
                "abstract_inverted_index": {
                    "We": [0],
                    "propose": [1],
                    "the": [2],
                    "Transformer": [3],
                    "architecture.": [4],
                },
            }
        ]
    }

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _req: httpx.Response(200, json=sample_payload))
    ) as client:
        provider = OpenAlexSearchProvider(client=client, retry_attempts=0)
        results = await provider.search("attention transformer", limit=5)

    assert len(results) == 1
    item = results[0]
    assert item.provider == "openalex"
    assert item.title == "Attention Is All You Need"
    assert item.abstract == "We propose the Transformer architecture."
    assert item.authors == ["Ashish Vaswani", "Noam Shazeer"]
    assert item.arxiv_id == "1706.03762"
    assert item.raw_metadata["pdf_url"] == "https://arxiv.org/pdf/1706.03762.pdf"
    assert item.access_status == SourceAccessStatus.FULL_TEXT_ACCESSIBLE
    assert item.source_type == SourceType.PREPRINT


# --- Normalization & Deduplication ---


def test_normalization_and_conservative_deduplication() -> None:
    assert normalize_doi("https://doi.org/10.1000/XYZ.") == "10.1000/xyz"
    assert normalize_doi("not-a-doi") is None
    assert normalize_arxiv_id("https://arxiv.org/pdf/2401.12345v3.pdf") == "2401.12345"
    assert (
        canonicalize_url("HTTPS://Example.COM/paper/?utm_source=x&id=1&fbclid=abc#sec")
        == "https://example.com/paper?id=1"
    )
    assert canonicalize_url("javascript:alert(1)") is None

    # Same title/different authors must NOT merge conservatively.
    assert (
        titles_match_conservatively(
            "Retrieval Augmented Generation Survey",
            ["Alice Smith"],
            "Retrieval Augmented Generation Survey",
            ["Zack Brown"],
        )
        is False
    )
    assert (
        titles_match_conservatively(
            "Retrieval-Augmented Generation for QA",
            ["Alice Smith"],
            "Retrieval Augmented Generation for QA",
            ["A. Smith"],
        )
        is True
    )

    # Deduplicate by DOI, URL, and conservative title while upgrading access_status.
    r1 = SearchResult(
        provider="semantic_scholar",
        title="RAG vs Fine-Tuning",
        authors=["Alice Smith"],
        doi="https://doi.org/10.1000/ABC",
        canonical_url="https://semanticscholar.org/paper/1",
        access_status=SourceAccessStatus.ABSTRACT_ONLY,
        raw_metadata={"s2": True},
    )
    r2 = SearchResult(
        provider="arxiv",
        title="RAG vs Fine-Tuning",
        authors=["Alice Smith", "Bob Jones"],
        doi="10.1000/abc",
        arxiv_id="2401.00001v2",
        canonical_url="https://arxiv.org/abs/2401.00001",
        access_status=SourceAccessStatus.FULL_TEXT_ACCESSIBLE,
        raw_metadata={"ax": True},
    )
    r3 = SearchResult(
        provider="tavily",
        title="Enterprise AI Guide",
        canonical_url="https://example.org/guide?utm_medium=email",
        access_status=SourceAccessStatus.ABSTRACT_ONLY,
    )
    r4 = SearchResult(
        provider="tavily",
        title="Enterprise AI Guide",
        canonical_url="https://example.org/guide/",
        access_status=SourceAccessStatus.METADATA_ONLY,
    )

    deduped = deduplicate_results([r1, r2, r3, r4])
    assert len(deduped) == 2
    merged = deduped[0]
    assert merged.access_status == SourceAccessStatus.FULL_TEXT_ACCESSIBLE
    assert merged.arxiv_id == "2401.00001"
    assert set(merged.raw_metadata["providers"].keys()) == {"semantic_scholar", "arxiv"}


# --- Concurrent Search Orchestration, Partial Failure Isolation & Sources API ---


async def test_search_round_isolates_provider_failures_and_serves_sources_api() -> None:
    factory, engine = await _make_db()
    settings = Settings(
        _env_file=None,
        app_env="test",
        search_max_queries_per_sub_question=2,
        max_sources_per_sub_question=5,
        max_sources_per_session=10,
    )
    try:
        async with factory() as db:
            # Approval gate: draft session cannot be searched.
            draft = ResearchSession(
                research_question="Unapproved question?",
                status=SessionStatus.DRAFT,
                scope_config={"source_types": ["academic", "web"]},
            )
            db.add(draft)
            await db.commit()
            with pytest.raises(ConflictError) as unapproved_exc:
                await run_search_round(
                    db, session_id=draft.id, providers=[], round_number=0, settings=settings
                )
            assert unapproved_exc.value.code == "plan_not_approved"

            # Create approved session in searching state.
            session = ResearchSession(
                research_question="When is RAG preferable to fine-tuning?",
                status=SessionStatus.SEARCHING,
                scope_config={"source_types": ["academic", "web"], "max_sources": 10},
            )
            db.add(session)
            await db.flush()
            from datetime import UTC, datetime

            plan = ResearchPlan(
                session_id=session.id,
                version=1,
                plan_json={},
                approved_at=datetime.now(UTC),
            )
            db.add(plan)
            await db.flush()
            sq = SubQuestion(
                plan_id=plan.id,
                question="How does knowledge update frequency affect RAG vs fine-tuning?",
                search_queries=["q1", "q2", "q3_should_be_capped"],
                display_order=0,
            )
            db.add(sq)
            await db.commit()
            session_id = session.id

            # Bound check on round_number.
            with pytest.raises(ValidationAppError):
                await run_search_round(
                    db, session_id=session_id, providers=[], round_number=3, settings=settings
                )

            arxiv_stub = _StubSearchProvider(
                "arxiv",
                "academic",
                results=[
                    SearchResult(
                        provider="arxiv",
                        title="Dynamic Knowledge RAG Study",
                        authors=["Alice Smith"],
                        doi="10.1000/dyn.1",
                        arxiv_id="2402.00001",
                        canonical_url="https://arxiv.org/abs/2402.00001",
                        source_type=SourceType.PREPRINT,
                        access_status=SourceAccessStatus.FULL_TEXT_ACCESSIBLE,
                    )
                ],
            )
            s2_stub = _StubSearchProvider(
                "semantic_scholar",
                "academic",
                error=ProviderError(
                    provider="semantic_scholar",
                    code="rate_limited",
                    message="Semantic Scholar rate limit reached.",
                    is_rate_limited=True,
                ),
            )

            summary = await run_search_round(
                db,
                session_id=session_id,
                providers=[arxiv_stub, s2_stub],
                skipped_providers=["tavily:api_key_missing"],
                round_number=0,
                settings=settings,
            )

            # Query cap enforced (2 of 3 queries executed per provider = 4 total).
            assert len(arxiv_stub.calls) == 2
            assert summary.total_queries == 4
            assert summary.succeeded_queries == 2
            assert summary.failed_queries == 2
            assert summary.added_sources == 1
            assert summary.updated_sources == 0
            assert summary.skipped_providers == ["tavily:api_key_missing"]

            runs = await list_session_search_runs(db, session_id=session_id)
            assert len(runs) == 4
            assert {r.status for r in runs} == {
                SearchRunStatus.COMPLETED,
                SearchRunStatus.RATE_LIMITED,
            }

            events = await list_session_events(db, session_id=session_id)
            assert [e.event_type for e in events] == [
                EventType.SEARCH_STARTED,
                EventType.SOURCE_ADDED,
                EventType.SEARCH_COMPLETED,
            ]

        # Test GET /api/v1/sessions/{session_id}/sources endpoint & filters.
        app = create_app(settings, manager=DatabaseManager())

        async def _override_db() -> AsyncGenerator[AsyncSession, None]:
            async with factory() as db_session:
                yield db_session

        app.dependency_overrides[get_db_session] = _override_db

        with TestClient(app) as client:
            resp = client.get(f"/api/v1/sessions/{session_id}/sources")
            assert resp.status_code == 200
            payload = resp.json()
            sources = payload["sources"]
            assert payload["total_count"] == 1
            assert len(sources) == 1
            assert sources[0]["providers"] == ["arxiv"]
            assert sources[0]["access_status"] == "full_text_accessible"
            assert "search_runs" in payload

            filtered = client.get(
                f"/api/v1/sessions/{session_id}/sources",
                params={"access_status": "metadata_only"},
            )
            assert filtered.status_code == 200
            assert filtered.json()["sources"] == []

            assert client.get(f"/api/v1/sessions/{uuid4()}/sources").status_code == 404
            assert UUID(sources[0]["session_id"]) == session_id
    finally:
        await engine.dispose()
