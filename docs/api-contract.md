# Veritas Research — Phase 0 Scope & Contract Agreement

> **Owner:** Mitanshu (Frontend, Evaluation, Docs, Demo)  
> **Status:** Phase 0 Baseline  
> **Companion docs:** `prd_4.md`, `mitanshuimplementation.md`

## 1. Product Scope Summary

- **Primary user:** Undergraduate and graduate students conducting academic/technical literature reviews.
- **Core differentiator:** Claim-level evidence traceability and verification across stable IDs:
  ```text
  session_id -> sub_question_id -> source_id -> passage_id -> claim_id -> claim_evidence_id -> report_block.claim_id
  ```
- **Primary demo question:**
  > *"When is retrieval-augmented generation (RAG) preferable to fine-tuning for enterprise question answering, and what trade-offs should a team consider?"*
- **P0 scope (Phases 0–10, 12–13):**
  - Session creation, reload, cancel
  - Editable research plan + explicit approval gate
  - Source discovery list & access labels
  - Exact stored passage viewer
  - Claims review & 5-status verification results
  - Evidence-gap & limitations transparency (rounds 0–2)
  - Structured report + clickable claim evidence inspector
  - Live SSE progress with deduplication and REST recovery
  - Reproducible evaluation harness + frontend/E2E tests + docs/demo
- **P1 scope (Phase 11 — included):**
  - Grounded follow-up Q&A panel scoped to collected evidence
  - Markdown report export (`/api/v1/sessions/{id}/export.md`)

## 2. Ownership Boundaries

- **Mitanshu owns:** `frontend/`, `evaluation/`, `docs/`, `README.md`, `scripts/demo/`
- **Sakar owns (read-only for Mitanshu):** `backend/`, `docker-compose.yml`, `.env.example`, `.gitignore`, `contracts/openapi.json`

## 3. Exact Backend Enum Contract

Frontend consumes these exact values without renaming:

- **Session status:** `draft`, `planning`, `awaiting_approval`, `searching`, `extracting`, `verifying`, `gap_searching`, `generating_report`, `completed`, `failed`, `cancelled`
- **Evidence relation:** `supports`, `contradicts`, `mentions_only`, `unrelated`, `unclear`
- **Aggregate claim status:** `supported`, `contradicted`, `unsupported`, `disputed`, `needs_review`
- **Source access status:** `metadata_only`, `abstract_only`, `full_text_accessible`, `inaccessible`
- **Passage type:** `full_text`, `abstract`, `snippet`

## 4. API Endpoints Consumed (`/api/v1`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Backend connection check |
| `POST` | `/api/v1/sessions` | Submit a new research question |
| `GET` | `/api/v1/sessions/{id}` | Load session and status |
| `GET` | `/api/v1/sessions/{id}/plan` | Load research plan |
| `PUT` | `/api/v1/sessions/{id}/plan` | Save plan edits |
| `POST` | `/api/v1/sessions/{id}/approve-plan` | Approve plan and start research |
| `POST` | `/api/v1/sessions/{id}/cancel` | Cancel active workflow when allowed |
| `GET` | `/api/v1/sessions/{id}/events` | Subscribe to SSE progress |
| `GET` | `/api/v1/sessions/{id}/sources` | Render source list |
| `GET` | `/api/v1/sessions/{id}/claims` | Render claims and statuses |
| `GET` | `/api/v1/claims/{claim_id}` | Open evidence inspector |
| `GET` | `/api/v1/sessions/{id}/report` | Render structured report |
| `POST` | `/api/v1/sessions/{id}/follow-ups` | Ask grounded follow-up (P1) |
| `GET` | `/api/v1/sessions/{id}/export.md` | Download Markdown report (P1) |

## 5. Temporary Dev Mock Mode Policy

Because `backend/` and `contracts/openapi.json` are not yet present in this repository, `frontend/` includes an optional mock API adapter controlled strictly by `VITE_USE_MOCK_API=true`.

- **Default:** `VITE_USE_MOCK_API` is `false` (connects to `VITE_API_BASE_URL`, defaulting to `http://localhost:8000`).
- When mock mode is enabled, the UI explicitly labels responses as **Demo / Mock Mode** and never disguises mock responses as live provider searches.
- Once Sakar commits `contracts/openapi.json`, TypeScript types in `frontend/src/types/` will be synced/generated from it.

## 6. Note on `.gitignore`

Per ownership boundaries, root `.gitignore` belongs to Sakar. A frontend-scoped `frontend/.gitignore` is included for `node_modules/`, `dist/`, and local `.env` files.
