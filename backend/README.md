# Veritas Research — Backend

FastAPI + SQLAlchemy 2.x (async) + PostgreSQL/pgvector backend implementing the bounded, claim-level evidence verification workflow.

## Implemented phases (0–13)
- **Phase 0–1:** FastAPI `/api/v1` app, structured logging, centralized errors, CORS, async DB manager, Alembic + `pgvector` migrations.
- **Phase 2:** Domain models, composite same-session FK guards, state machine, sequenced `workflow_events`, session lifecycle APIs.
- **Phase 3:** LLM provider abstraction (`GeminiLLMProvider`), versioned planner prompt, plan edit/version/approval gate.
- **Phase 4:** arXiv, Semantic Scholar, and web search adapters, normalization, deduplication, concurrent orchestration, sources API.
- **Phase 5:** SSRF-safe document fetching, PDF/HTML parsing, chunking, embeddings, hybrid retrieval, passages API.
- **Phase 6:** Atomic claim extraction, strict passage-ID validation + 1 bounded repair attempt, qualifier preservation, conservative deduplication, claims list API.
- **Phase 7:** Claim-level verification service, verbatim quote validation (drops mismatched quotes), deterministic 5-status aggregation, append-only history, `GET /api/v1/claims/{claim_id}`.
- **Phase 8:** Evidence-gap detection, prioritization, duplicate-query suppression, hard 2-round follow-up cap, early stop on zero new evidence.
- **Phase 9:** Versioned structured report generator with strict same-session ID validation, Markdown fallback, `GET /api/v1/sessions/{id}/report`.
- **Phase 10:** Single bounded workflow orchestrator, cooperative cancellation, stale-session interruption recovery, `GET /api/v1/sessions/{id}/events` SSE replay/resume.
- **Phase 11 (P1):** Session-scoped follow-up Q&A (`POST /api/v1/sessions/{id}/follow-ups`) and Markdown export (`GET /api/v1/sessions/{id}/export.md`).
- **Phase 12:** Unit, integration, prompt-injection delimiter, and no-secret-leakage tests (`pytest`, zero live API keys required).
- **Phase 13:** Production `Dockerfile` and refreshed `contracts/openapi.json`.

## Local run & tests

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -e . aiosqlite pytest pytest-asyncio ruff
.\.venv\Scripts\ruff check app
.\.venv\Scripts\pytest
```

### Migrations & server

```powershell
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Deployment notes (no secrets in git)
- Configure `DATABASE_URL` (PostgreSQL with `pgvector`), `GEMINI_API_KEY`, and `CORS_ALLOWED_ORIGINS` (exact deployed frontend origin) in your host's secret manager.
- Disable proxy buffering on `GET /api/v1/sessions/{id}/events` (`X-Accel-Buffering: no` is already returned).
