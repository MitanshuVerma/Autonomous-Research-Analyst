# Veritas Research

**Evidence-grounded AI research assistant for students** — built for Cosmo Hacks 2026.

## The problem

Standard AI research assistants attach plausible citations to generated paragraphs, yet **a citation does not guarantee that the cited source actually supports the sentence**. Students conducting academic or technical research still have to manually check whether papers are full-text or abstract-only, whether claims overgeneralize, and whether other collected sources contradict the summary.

## Product overview & differentiator

**Veritas Research** structures research into an auditable, bounded workflow where **every factual claim in the final report links by stable ID directly to the verbatim stored source passage and verification rationale that evaluated it**.

- **Target user:** Students conducting academic and technical research.
- **Core differentiator:** Claim-level evidence traceability and passage-level verification (`supported`, `contradicted`, `unsupported`, `disputed`, `needs_review`) — preserving disagreement and uncertainty instead of hiding them.
- **Team division:**
  - **Mitanshu** — `frontend/`, `evaluation/`, `docs/`, `README.md`, `scripts/demo/`
  - **Sakar** — `backend/`, `docker-compose.yml`, root `.env.example`, root `.gitignore`, `contracts/openapi.json`

## Feature scope (P0 vs. P1)

### P0 (Core workflow)
- Research question intake with validation & scope preferences modal
- Editable research plan (`3–8` sub-questions, search queries, reorder, save via `PUT`) with explicit approval gate before any search runs
- Source discovery transparency (`metadata_only`, `abstract_only`, `full_text_accessible`, `inaccessible`), deduplication tags, and partial provider-failure notices
- Verbatim stored-passage inspection drawer with locators (page, section, paragraph, offsets) and explicit abstract/snippet warnings
- Extracted claims review grouped by sub-question with explicit **Awaiting verification** state prior to verifier completion
- Verification results interface covering all 5 aggregate statuses (icon + text + color), separate supporting/contradicting/other (`mentions_only`, `unrelated`, `unclear`) groups, validated quote spans only when confirmed against stored passage text, and scoping caveats
- Bounded evidence-gap search UI (initial round `0`, follow-up rounds `1–2`, early stop on no new evidence, unresolved gaps)
- Structured report where clicking any factual claim block by stable `claim_id` opens the side **Evidence Inspector** drawer (plus safe Markdown fallback)
- Live SSE progress stream (`14` exact event types), deduplication by ID/sequence, chronological ordering, reconnect + REST sync, zero fake progress percentages

### P1 (Included in frontend)
- Session-scoped grounded follow-up Q&A (`POST /api/v1/sessions/{id}/follow-ups`) with distinct **Insufficient evidence in this research set** state, contradiction preservation, and citations opening the shared Evidence Inspector
- Markdown report export (`GET /api/v1/sessions/{id}/export.md`) triggering downloads only after a successful response

## Architecture & evidence chain

```mermaid
flowchart LR
  User["Student (Browser)"] --> FE["React + Vite Frontend (frontend/)"]
  FE -->|"REST + SSE (/api/v1/*)"| BE["FastAPI Backend (backend/ - Sakar)"]
  BE --> DB["PostgreSQL + pgvector"]
  BE --> Prov["arXiv / Semantic Scholar / Web Search"]
  BE --> LLM["LLM Planner / Extractor / Verifier / Writer"]
  Eval["Python Evaluation Harness (evaluation/)"] -->|"Public REST APIs"| BE
```

### Stable ID evidence chain

```text
session_id
  └── sub_question_id
       └── source_id
            └── passage_id
                 └── claim_id
                      └── claim_evidence_id
                           └── report_block.claim_id
```

Clicking a claim in the report or follow-up Q&A **always** queries `GET /api/v1/claims/{claim_id}` using the stable `claim_id` — never text matching or citation numbers.

## Tech stack

| Layer | Technology | Why |
|---|---|---|
| Frontend | React 19, TypeScript (strict), Vite 6 | Fast dev loop and strict contract typing |
| Styling & motion | Tailwind CSS v4, Motion, GSAP, React Bits (`Galaxy`, `BlurText`, `AnimatedContent`) | High-contrast dark obsidian research workspace with crisp typography and GPU-friendly motion |
| Server state | TanStack Query v5 | Deterministic caching, invalidation on SSE events, retry and cancellation |
| Routing | React Router v7 | Deep-linkable sessions (`/sessions/:sessionId/*`) |
| Testing | Vitest, Testing Library, jsdom | Repeatable component and end-to-end mocked-API flow tests |
| Evaluation | Python 3.12 (stdlib) | Zero heavy dependencies; reproducible JSONL runners & metric math |

## Local setup

### 1. Frontend (`frontend/`)

Requirements: Node.js 20+ and npm.

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local   # optional; defaults to live API at http://localhost:8000
npm run dev
```

Open `http://localhost:5173/`.

### 2. Frontend environment variables (public only)

Never place LLM or search provider API keys in frontend environment variables.

| Variable | Default | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend base URL (no secrets) |
| `VITE_USE_MOCK_API` | `false` | Opt-in labeled mock adapter for UI previewing when backend is offline |

### 3. Backend (`backend/` — owned by Sakar)

Backend setup, database migrations, `docker-compose.yml`, and root `.env.example` are owned by Sakar on the `sakar` branch. Once merged with `main`, follow Sakar's backend run instructions (PostgreSQL + pgvector, Alembic migrations, FastAPI server on port `8000`, CORS allowing `http://localhost:5173`).

## Verification & evaluation commands

### Frontend checks

```powershell
cd frontend
npm run format:check
npm run lint
npm run typecheck
npm run build
npm test
```

### Evaluation harness (Python)

```powershell
python -m unittest evaluation/test_calculate_metrics.py
python evaluation/run_baseline.py --questions evaluation/dataset/questions.json --out evaluation/results/baseline_v1.jsonl --manual-input <path>
python evaluation/run_veritas.py --api-base-url http://localhost:8000 --session-ids <session_id> --out evaluation/results/veritas_v1.jsonl
python evaluation/calculate_metrics.py --gold <annotated_items.jsonl> --predictions evaluation/results/veritas_v1.jsonl --out evaluation/results/metrics_veritas_v1.json
```

See [evaluation/README.md](evaluation/README.md) and [evaluation/annotation_guide.md](evaluation/annotation_guide.md) for dataset schema, blind annotation instructions, and metric formulas.

### Demo preflight

```powershell
.\scripts\demo\preflight.ps1
```

## Documentation

- [docs/api-contract.md](docs/api-contract.md) — REST endpoints, exact enums, and SSE contract
- [docs/design-direction.md](docs/design-direction.md) — UI & visual principles
- [docs/deployment-checklist.md](docs/deployment-checklist.md) — Frontend deployment & CORS/SSE coordination
- [docs/integration-status.md](docs/integration-status.md) — `main` ↔ `sakar` branch integration gates
- [scripts/demo/demo-script.md](scripts/demo/demo-script.md) — 2–3 minute judge demo sequence

## Screenshots / GIF

> Pending live frontend + backend integration run on the demo question. Only real captures from the running application will be added here.

## Limitations & honest framing

- **Not universal truth:** *"Supported"* means supported by the **collected relevant passages**, not guaranteed universally true or complete literature coverage.
- **Source access limits:** Paywalled or abstract-only sources are explicitly labeled `abstract_only` or `metadata_only`; claims derived from them are never presented as full-paper verifications.
- **Bounded search:** Gap searches are strictly capped (initial round `0` + up to `2` follow-up rounds). Unresolved gaps remain visible.
- **No fabricated metrics:** Starter items in `evaluation/dataset/template_items.jsonl` are blank `pending_human_review` templates. Benchmark scores should only be reported after real human annotation.

## Known issues & future work

- Merge and align `sakar` backend branch (`Phases 0–6` pushed) with `main` (`frontend/`, `evaluation/`, `docs/`, `scripts/demo/`).
- Complete backend Phases 7–13 (verification, gap search, report generation, SSE orchestration, tests, hosted deployment).
- Populate real annotated claim–passage evaluation dataset and run baseline-vs-Veritas benchmark comparison.
- Add real application screenshots/GIF after end-to-end live integration.

## Prior work & AI usage disclosures

- Third-party UI libraries: React Bits (`Galaxy`, `BlurText`, `AnimatedContent`), Motion, GSAP, Lucide React, Tailwind CSS, TanStack Query, React Router.
- Complete Cosmo Hacks 2026 event-specific AI-assistance and prior-work disclosures before final submission.
