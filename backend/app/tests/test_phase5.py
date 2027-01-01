"""Phase 5 tests: SSRF defense, fetch limits, parsing, chunking, embeddings, and retrieval."""

import io
from collections.abc import AsyncGenerator
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.enums import EventType, PassageType, SourceAccessStatus, SourceType
from app.core.errors import ValidationAppError
from app.core.security import UnsafeURLError, validate_safe_url
from app.db.base import Base
from app.db.models import ResearchSession, Source, SourcePassage
from app.db.session import DatabaseManager, get_db_session
from app.main import create_app
from app.services.chunking import chunk_parsed_blocks, compute_content_hash
from app.services.document_fetch import fetch_document
from app.services.embeddings import EmbeddingProvider, GeminiEmbeddingProvider
from app.services.event_publisher import list_session_events
from app.services.parsing import ParsingError, parse_html_bytes, parse_pdf_bytes
from app.services.retrieval import ingest_source_passages, retrieve_passages_for_query


def _public_dns(_host: str) -> list[str]:
    return ["93.184.216.34"]


def _private_dns(_host: str) -> list[str]:
    return ["10.0.0.5"]


def _build_valid_pdf_bytes(text: str = "Hello Veritas Research PDF") -> bytes:
    """Create a real readable single-page PDF in memory without external binary fixtures."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)

    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    font_dict = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_ref = writer._add_object(font_dict)
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
    )
    stream = DecodedStreamObject()
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream.set_data(f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(stream)

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


class _StubEmbeddingProvider(EmbeddingProvider):
    def __init__(self, model: str = "embed-v1", dim: int = 3) -> None:
        self._model = model
        self._dim = dim

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def dimension(self) -> int:
        return self._dim

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for t in texts:
            low = t.lower()
            vectors.append(
                [
                    1.0 if "rag" in low else 0.1,
                    1.0 if "fine" in low else 0.1,
                    0.5 if "cost" in low else 0.1,
                ][: self._dim]
            )
        return vectors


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


# --- SSRF & Document Fetch ---


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://localhost:8000/secret",
        "http://127.0.0.1/admin",
        "http://[::1]/admin",
        "http://10.0.0.1/internal",
        "http://172.16.0.5/internal",
        "http://192.168.1.1/router",
        "http://169.254.169.254/latest/meta-data/",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "https://user:pass@example.com/paper",
    ],
)
def test_ssrf_validator_blocks_unsafe_urls(bad_url: str) -> None:
    with pytest.raises(UnsafeURLError):
        validate_safe_url(bad_url, resolver=_public_dns)


def test_ssrf_validator_blocks_private_dns_resolution_and_allows_public() -> None:
    with pytest.raises(UnsafeURLError):
        validate_safe_url("https://internal.example.org/doc", resolver=_private_dns)

    assert (
        validate_safe_url("https://arxiv.org/pdf/2401.12345.pdf", resolver=_public_dns)
        == "https://arxiv.org/pdf/2401.12345.pdf"
    )


async def test_document_fetch_blocks_unsafe_redirect_paywall_and_oversized_body() -> None:
    # Redirect to loopback must be blocked before contacting target.
    def _redirect_to_private(req: httpx.Request) -> httpx.Response:
        assert "127.0.0.1" not in str(req.url)
        return httpx.Response(302, headers={"location": "http://127.0.0.1/secret"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(_redirect_to_private)) as client:
        res = await fetch_document(
            "https://example.org/start", resolver=_public_dns, client=client
        )
        assert res.status == "unsafe_url"

    # Paywall / auth responses must be respected without bypass.
    def _paywall(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="Subscription required")

    async with httpx.AsyncClient(transport=httpx.MockTransport(_paywall)) as client:
        res = await fetch_document(
            "https://publisher.example.org/paper", resolver=_public_dns, client=client
        )
        assert res.status == "paywalled_or_restricted"

    # Oversized content-length rejected.
    def _huge(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/plain", "content-length": "999999"},
            content=b"x" * 100,
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_huge)) as client:
        res = await fetch_document(
            "https://example.org/big.txt", max_bytes=1024, resolver=_public_dns, client=client
        )
        assert res.status == "too_large"

    # Unsupported content-type rejected.
    def _binary(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, headers={"content-type": "application/octet-stream"}, content=b"\x00\x01"
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_binary)) as client:
        res = await fetch_document(
            "https://example.org/file.bin", resolver=_public_dns, client=client
        )
        assert res.status == "unsupported_content_type"


# --- Parsing & Chunking ---


def test_pdf_and_html_parsing_and_corrupt_pdf_handling() -> None:
    pdf_bytes = _build_valid_pdf_bytes("RAG reduces stale hallucinations in enterprise QA.")
    pdf_blocks = parse_pdf_bytes(pdf_bytes)
    assert len(pdf_blocks) == 1
    assert pdf_blocks[0].page_number == 1
    assert "RAG reduces stale hallucinations" in pdf_blocks[0].text

    with pytest.raises(ParsingError):
        parse_pdf_bytes(b"%PDF-corrupt-bytes")
    with pytest.raises(ParsingError):
        parse_pdf_bytes(b"")

    html = b"""
    <html>
      <head><script>alert(1)</script><style>body{}</style></head>
      <body>
        <nav>Menu link</nav>
        <main>
          <h2>Knowledge Freshness</h2>
          <p>RAG retrieves updated documents at inference time.</p>
          <p>Fine-tuning requires periodic retraining runs.</p>
        </main>
        <footer>Copyright</footer>
      </body>
    </html>
    """
    html_blocks = parse_html_bytes(html)
    assert len(html_blocks) == 2
    assert all(b.section_title == "Knowledge Freshness" for b in html_blocks)
    assert "alert(1)" not in " ".join(b.text for b in html_blocks)
    assert "Menu link" not in " ".join(b.text for b in html_blocks)

    chunks = chunk_parsed_blocks(html_blocks, passage_type=PassageType.FULL_TEXT, max_chars=200)
    assert len(chunks) == 1
    assert chunks[0].section_title == "Knowledge Freshness"
    assert chunks[0].content_hash == compute_content_hash(chunks[0].text)


# --- Embeddings Dimension Validation ---


async def test_gemini_embedding_provider_validates_dimension_and_uses_header_auth() -> None:
    captured_headers: dict[str, str] = {}

    def _bad_dim(req: httpx.Request) -> httpx.Response:
        captured_headers.update(dict(req.headers))
        return httpx.Response(200, json={"embeddings": [{"values": [0.1, 0.2]}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(_bad_dim)) as client:
        provider = GeminiEmbeddingProvider(
            api_key="embed-secret-key",
            model="text-embedding-004",
            dimension=3,
            client=client,
        )
        with pytest.raises(ValidationAppError) as exc:
            await provider.embed_texts(["sample"])
        assert exc.value.code == "embedding_dimension_mismatch"
        assert captured_headers.get("x-goog-api-key") == "embed-secret-key"


# --- Ingestion, Fallback, Hybrid Retrieval & Passage Inspection API ---


async def test_ingestion_fallback_retrieval_and_passage_inspection_api() -> None:
    factory, engine = await _make_db()
    settings = Settings(_env_file=None, app_env="test")
    embedder = _StubEmbeddingProvider(model="embed-v1", dim=3)
    pdf_bytes = _build_valid_pdf_bytes(
        "RAG enables live knowledge updates without retraining the base model."
    )

    def _router(req: httpx.Request) -> httpx.Response:
        if str(req.url).endswith("open.pdf"):
            return httpx.Response(
                200, headers={"content-type": "application/pdf"}, content=pdf_bytes
            )
        if str(req.url).endswith("paywalled"):
            return httpx.Response(403, text="Paywall")
        return httpx.Response(200, headers={"content-type": "application/pdf"}, content=b"bad-pdf")

    try:
        async with factory() as db:
            session_a = ResearchSession(research_question="RAG vs fine-tuning?", scope_config={})
            session_b = ResearchSession(research_question="Other session?", scope_config={})
            db.add_all([session_a, session_b])
            await db.flush()

            src_pdf = Source(
                session_id=session_a.id,
                title="Open PDF Paper",
                authors=["Alice Smith"],
                canonical_url="https://example.org/open.pdf",
                source_type=SourceType.PREPRINT,
                access_status=SourceAccessStatus.FULL_TEXT_ACCESSIBLE,
            )
            src_paywall = Source(
                session_id=session_a.id,
                title="Paywalled Paper",
                authors=["Bob Jones"],
                abstract="Abstract says fine-tuning helps teach domain output formatting.",
                canonical_url="https://publisher.example.org/paywalled",
                source_type=SourceType.PAPER,
                access_status=SourceAccessStatus.ABSTRACT_ONLY,
            )
            src_corrupt = Source(
                session_id=session_a.id,
                title="Broken PDF Paper",
                authors=[],
                abstract=None,
                canonical_url="https://example.org/broken.pdf",
                source_type=SourceType.PAPER,
                access_status=SourceAccessStatus.METADATA_ONLY,
            )
            db.add_all([src_pdf, src_paywall, src_corrupt])
            await db.commit()

            async with httpx.AsyncClient(transport=httpx.MockTransport(_router)) as client:
                s1 = await ingest_source_passages(
                    db,
                    source=src_pdf,
                    settings=settings,
                    embedding_provider=embedder,
                    resolver=_public_dns,
                    http_client=client,
                )
                s2 = await ingest_source_passages(
                    db,
                    source=src_paywall,
                    settings=settings,
                    embedding_provider=embedder,
                    resolver=_public_dns,
                    http_client=client,
                )
                s3 = await ingest_source_passages(
                    db,
                    source=src_corrupt,
                    settings=settings,
                    embedding_provider=embedder,
                    resolver=_public_dns,
                    http_client=client,
                )

            assert s1.access_status == SourceAccessStatus.FULL_TEXT_ACCESSIBLE
            assert s1.passage_count == 1
            assert s1.used_fallback is False

            assert s2.access_status == SourceAccessStatus.ABSTRACT_ONLY
            assert s2.passage_count == 1
            assert s2.used_fallback is True

            assert s3.access_status == SourceAccessStatus.METADATA_ONLY
            assert s3.passage_count == 0

            # Add an incompatible embedding-model passage to verify silent mixing is blocked.
            db.add(
                SourcePassage(
                    session_id=session_a.id,
                    source_id=src_pdf.id,
                    passage_type=PassageType.SNIPPET,
                    text="Old embedding version passage about RAG.",
                    content_hash=compute_content_hash("Old embedding version passage about RAG."),
                    embedding=[0.9, 0.9],
                    embedding_model="old-model",
                    embedding_dimension=2,
                )
            )
            await db.commit()

            retrieved = await retrieve_passages_for_query(
                db,
                session_id=session_a.id,
                query="RAG live knowledge updates",
                top_k=5,
                embedding_provider=embedder,
            )
            assert len(retrieved) == 3
            assert retrieved[0].source_id == src_pdf.id
            assert retrieved[0].retrieval_mode == "hybrid"
            assert retrieved[0].page_number == 1
            # Incompatible embedding passage falls back cleanly to keyword_only, never crashes.
            old_item = next(r for r in retrieved if "Old embedding" in r.text)
            assert old_item.retrieval_mode == "keyword_only"
            assert old_item.semantic_score is None

            events = await list_session_events(db, session_id=session_a.id)
            assert [e.event_type for e in events] == [
                EventType.PASSAGE_EXTRACTED,
                EventType.PASSAGE_EXTRACTED,
            ]

            session_a_id = session_a.id
            session_b_id = session_b.id
            src_pdf_id = src_pdf.id

        # API check: exact passage + locator retrieved, wrong-session source rejected with 404.
        app = create_app(settings, manager=DatabaseManager())

        async def _override_db() -> AsyncGenerator[AsyncSession, None]:
            async with factory() as db_session:
                yield db_session

        app.dependency_overrides[get_db_session] = _override_db

        with TestClient(app) as client:
            ok_resp = client.get(f"/api/v1/sessions/{session_a_id}/sources/{src_pdf_id}/passages")
            assert ok_resp.status_code == 200
            passages = ok_resp.json()
            assert passages[0]["page_number"] == 1
            assert passages[0]["passage_type"] == "full_text"
            assert "RAG enables live knowledge updates" in passages[0]["text"]

            wrong_sess = client.get(
                f"/api/v1/sessions/{session_b_id}/sources/{src_pdf_id}/passages"
            )
            assert wrong_sess.status_code == 404
            missing_src = client.get(
                f"/api/v1/sessions/{session_a_id}/sources/{uuid4()}/passages"
            )
            assert missing_src.status_code == 404
    finally:
        await engine.dispose()
