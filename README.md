<div align="center">

# VERITAS RESEARCH

### An evidence-grounded AI research assistant that verifies *every factual claim* against the exact passage it cites.

*A citation should prove a claim, not just decorate a paragraph.*

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](backend/pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](backend/app/main.py)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](frontend/package.json)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7_strict-3178C6?logo=typescript&logoColor=white)](frontend/tsconfig.json)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16_%2B_pgvector-4169E1?logo=postgresql&logoColor=white)](docker-compose.yml)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?logo=tailwindcss&logoColor=white)](frontend/package.json)
[![Cosmo Hacks 2026](https://img.shields.io/badge/Cosmo_Hacks-2026-6D28D9)](https://github.com/MitanshuVerma/Autonomous-Research-Analyst)
[![Status](https://img.shields.io/badge/Phases-0--13_Complete-16A34A)](backend/README.md)

**Cosmo Hacks 2026 · Evidence-Grounded AI Research Assistant for Students**

### [Quick Start &rarr;](#run-it-yourself) · [How It Works &rarr;](#how-it-works) · [Demo Script &rarr;](#judge-demo-walkthrough) · [Team & Contact &rarr;](#team)

An auditable, bounded research workflow for academic and technical literature reviews:<br>every claim in the final report links by **stable ID** directly to its verbatim stored source passage and verification verdict.

</div>

---

## Two ways to run Veritas Research

The same React workspace works against the live FastAPI backend or in an explicitly labeled mock preview mode for quick UI inspection.

| | **Live full-stack mode** *(default)* | **Mock preview mode** *(opt-in)* |
|---|---|---|
| **Start** | FastAPI on `http://localhost:8000` + Vite on `http://localhost:5173` | `VITE_USE_MOCK_API=true npm run dev` |
| **Data** | Real sources retrieved from **arXiv**, **Semantic Scholar**, and **Tavily Web Search** | Pre-seeded sample responses in `frontend/src/api/mockStore.ts` |
| **Backend** | FastAPI, SQLAlchemy 2 async, PostgreSQL 16 + `pgvector`, Gemini LLM & embeddings | In-browser mock adapter with matching wire contract |
| **Verification** | Passage-level verification with verbatim quote checks & deterministic 5-status rollup | Simulated verdicts for UI walkthroughs |
| **Progress** | Real Server-Sent Events (`GET /api/v1/sessions/{id}/events`) with sequence replay | Simulated stage progression |
| **Persistence** | Durable 11-table PostgreSQL schema with append-only `claim_evidence` history | Lives in browser memory only |
| **Labelling** | Live status badge from `GET /api/v1/health` | Always displays **Demo / Mock Mode** — never disguised as live search |

```mermaid
flowchart LR
    Load["Frontend loads<br/>(frontend/)"] --> Flag{"VITE_USE_MOCK_API<br/>== 'true'?"}
    Flag -->|"no (default)"| Live["Live Mode<br/>FastAPI + PostgreSQL/pgvector<br/>real providers & SSE stream"]
    Flag -->|"yes (opt-in)"| Mock["Mock Preview Mode<br/>in-browser mockStore.ts<br/>explicitly labeled"]
    Live --> Health["GET /api/v1/health<br/>confirms backend connectivity"]
    style Live fill:#16241b,stroke:#22c55e,color:#fff
    style Mock fill:#2a1f14,stroke:#e35b35,color:#fff
```

---

## The problem: why Veritas Research exists

Students and researchers increasingly rely on AI assistants to synthesize literature, compare technical approaches, and write first drafts. Those tools look authoritative — they emit fluent prose dotted with bracketed citations — yet they routinely fail at the one thing academic research requires: **trustworthy verification**.

1. **A citation does not guarantee support.** Many AI answers attach a real paper's title or URL to a sentence the paper never actually says, or subtly overgeneralize a narrow finding.
2. **Source access is silently hidden.** Assistants mix full-text papers, paywalled abstracts, and short search snippets in the same paragraph without telling the reader whether the underlying study was actually read.
3. **Disagreement gets smoothed away.** When two credible sources conflict, typical summaries collapse them into a single confident sentence instead of preserving the dispute.
4. **No audit trail.** Readers cannot inspect the exact passage, page/section locator, or verification rationale behind a claim without redoing the entire literature search by hand.

Standard AI research assistants ask: *"what is a plausible answer with links attached?"*

Veritas Research asks a different question: **"which exact stored passage supports, contradicts, or fails to support each atomic claim — and what remains unknown?"**

```mermaid
flowchart LR
    subgraph Standard["Standard AI Research Assistant"]
        direction TB
        S1["Research question"] --> S2["Hidden search + synthesis"]
        S2 --> S3["Fluent paragraph with<br/>plausible-looking citations"]
        S3 --> S4["Reader must manually verify<br/>every paper, quote, and caveat"]
    end
    subgraph Veritas["Veritas Research"]
        direction TB
        V1["Research question"] --> V2["Editable plan +<br/>human approval gate"]
        V2 --> V3["Multi-source discovery<br/>with access-status labels"]
        V3 --> V4["Verbatim stored passages<br/>+ atomic claim extraction"]
        V4 --> V5["Claim-level verifier +<br/>exact quote validation"]
        V5 --> V6["Report linked by stable claim_id<br/>with contradictions & gaps visible"]
    end
    style Standard fill:#2a1a1a,stroke:#ef4444,color:#fff
    style Veritas fill:#16241b,stroke:#22c55e,color:#fff
```

Two principles shape the design:

- **Evidence over fluency.** A claim earns a `supported` badge only when a stored passage directly supports it with no offsetting contradiction. Disagreements become `disputed`; missing proof becomes `unsupported` or `needs_review`.
- **Bounded, transparent automation.** Nothing searches until the user approves the plan, gap follow-ups are hard-capped at **2 extra rounds**, paywalled sources are labeled honestly, and every step streams real backend events rather than fake progress bars.

---

## Case study: the canonical demo question

To see why claim-level verification matters, consider the project's primary demo question:

> *"When is retrieval-augmented generation (RAG) preferable to fine-tuning for enterprise question answering, and what trade-offs should a team consider?"*

A generic assistant produces a tidy comparison table with a handful of links. Veritas breaks that question into editable sub-questions, retrieves real sources, stores verifiable passages, extracts atomic claims with qualifiers intact, and lets judges click **any** sentence in the final report to inspect the exact evidence behind it.

```mermaid
flowchart LR
    Q["Demo Question:<br/>RAG vs. Fine-Tuning<br/>for Enterprise QA"] --> P["Approved Plan<br/>3–8 sub-questions<br/>(edited by student)"]
    P --> S["Sources Found<br/>arXiv · Semantic Scholar · Tavily<br/>tagged: full_text / abstract / metadata"]
    S --> C["Atomic Claim<br/>e.g., freshness, hallucination,<br/>latency & cost trade-off"]
    C --> V{"Passage Verifier<br/>checks verbatim text"}
    V -->|"support only"| OK["supported<br/>+ validated quote"]
    V -->|"support + conflict"| DISP["disputed<br/>both sides preserved"]
    V -->|"abstract / unclear"| REV["needs_review<br/>access caveat shown"]
    V -->|"no direct proof"| UNS["unsupported<br/>flagged for gap search"]
    style OK fill:#16241b,stroke:#22c55e,color:#fff
    style DISP fill:#2a1f14,stroke:#e35b35,color:#fff
    style REV fill:#1e1b4b,stroke:#818cf8,color:#fff
    style UNS fill:#2a1a1a,stroke:#ef4444,color:#fff
```

---

## The four pillars

### 1. Plan-First Research & Approval Gate

No external search runs behind the student's back. Submitting a question invokes the versioned planner prompt to produce **3–8 editable sub-questions** with suggested queries. Students can rewrite, add, delete, or reorder sub-questions, save edits via `PUT /api/v1/sessions/{id}/plan`, and explicitly trigger `POST /api/v1/sessions/{id}/approve-plan` to start execution.

### 2. Multi-Source Discovery & Access Transparency

Search runs concurrently across **arXiv**, **Semantic Scholar**, and **Tavily Web Search** with normalization, deduplication, and explicit provider-failure reporting (partial failures never silently erase results). Every source is tagged with its real access status:

| Access status | Meaning |
|---|---|
| `full_text_accessible` | Full PDF or HTML/text document fetched lawfully, parsed, chunked, and embedded |
| `abstract_only` | Only an abstract was available; claims carry an explicit abstract-only warning |
| `metadata_only` | Title/authors/identifiers only — no body text verified |
| `inaccessible` | Paywalled/restricted (`401`/`402`/`403`/`451`), unsafe URL, oversized, or failed fetch |

Document fetching enforces strict **SSRF protection** (`backend/app/core/security.py`), DNS IP checks, allowed content types (`application/pdf`, `text/html`, `application/xhtml+xml`, `text/plain`), redirect limits, and a configurable byte cap (`MAX_FETCH_BYTES`, default 5 MB).

### 3. Atomic Claim Extraction & Verbatim Passage Verification

Stored passages are indexed with **PostgreSQL + `pgvector`** for hybrid session-scoped retrieval. Atomic claims are extracted with qualifiers preserved and **strict passage-ID validation** (plus 1 bounded repair attempt if the LLM emits an invalid ID). Each claim is then verified **one passage at a time** — the verifier sees *only* the claim, one stored passage, and source metadata, with untrusted passage text isolated inside prompt-injection delimiters.

Any quoted span returned by the verifier is checked verbatim against the stored passage text (`validate_exact_quote`). **Mismatched or paraphrased quotes are dropped rather than displayed.**

### 4. Bounded Gap Search & Auditable Reporting

After initial verification (round `0`), Veritas inspects persisted claims and passages for material gaps (`missing_passages`, `unsupported_claim`, `disputed_claim`, `abstract_or_snippet_only`), suppresses duplicate queries, and runs **at most 2 follow-up search rounds** (`MAX_GAP_SEARCH_ROUNDS = 2`). It stops early if no new evidence is found, then compiles a versioned structured report covering:

- Executive summary
- Scope & verification method
- Key findings
- Agreements & disagreements
- Evidence gaps & limitations
- References

Clicking **any** factual block in the report or follow-up Q&A queries `GET /api/v1/claims/{claim_id}` directly by its stable UUID — never fragile text matching or citation numbers.

---

## Capabilities

| Capability | Priority | Where to see it |
|---|---|---|
| Research question intake, validation & scope preferences modal | P0 | `frontend/src/features/research-home/` |
| Editable research plan (`3–8` sub-questions), versioning & explicit approval gate | P0 | `plan-review/` · `routes/plans.py` |
| Concurrent arXiv, Semantic Scholar & Tavily search with deduplication & partial-failure notices | P0 | `sources/` · `providers/` · `services/search.py` |
| SSRF-safe PDF/HTML/text fetching, chunking, Gemini embeddings & hybrid `pgvector` retrieval | P0 | `services/document_fetch.py`, `parsing.py`, `chunking.py`, `retrieval.py` |
| Verbatim stored-passage viewer drawer with page/section/offset locators & access warnings | P0 | `passages/` · `GET .../sources/{source_id}/passages` |
| Atomic claim extraction with strict passage-ID validation, 1 repair loop & qualifier preservation | P0 | `claims/` · `services/claim_extraction.py` |
| Claim-level verification: verbatim quote validation, 5 aggregate statuses, append-only history | P0 | `verification/` · `services/verification.py` |
| Bounded gap search (round `0` + max `2` follow-ups), duplicate suppression, early stop | P0 | `gaps/` · `services/gap_search.py` |
| Versioned structured report with same-session ID validation & clickable **Evidence Inspector** | P0 | `report/` · `evidence-inspector/` · `services/report_generation.py` |
| Live SSE progress stream (`14` exact event types), replay/resume, dedup & interruption recovery | P0 | `progress/` · `routes/events.py` · `services/workflow.py` |
| Session-scoped grounded follow-up Q&A with explicit *Insufficient evidence* & dispute handling | P1 | `follow-up/` · `services/follow_up.py` |
| Markdown report export (`Content-Type: text/markdown`) | P1 | `ExportMarkdownButton.tsx` · `GET .../export.md` |
| Reproducible evaluation harness (baseline vs. Veritas, blind annotation guide, metric math) | P0 | `evaluation/` |

---

## How it works

Every session follows one auditable pipeline: **plan → approve → search → extract → verify → bounded gap search → report → inspect**.

### End-to-end execution sequence

```mermaid
sequenceDiagram
    autonumber
    actor Student as Student (Browser)
    participant FE as React + Vite Frontend
    participant API as FastAPI Orchestrator
    participant DB as PostgreSQL + pgvector
    participant Src as arXiv / S2 / Tavily
    participant LLM as Gemini LLM + Embeddings

    Student->>FE: Submit research question
    FE->>API: POST /api/v1/sessions
    API->>LLM: Versioned planner prompt
    LLM-->>API: 3–8 sub-questions + queries
    API->>DB: Persist session & plan (awaiting_approval)
    API-->>FE: Session + draft plan

    Student->>FE: Edit, reorder & approve plan
    FE->>API: PUT .../plan, then POST .../approve-plan
    Note over API: Gate passed: search starts ONLY now

    FE->>API: GET .../events (SSE stream + last_event_id replay)
    API->>Src: Concurrent search (round 0)
    Src-->>API: Candidate sources (normalized & deduped)
    API->>Src: SSRF-safe fetch (PDF / HTML / text)
    API->>LLM: Chunk + embed stored passages
    API->>DB: Save sources + source_passages (pgvector)

    API->>LLM: Atomic claim extraction + strict ID validation
    API->>DB: Persist claims (with optional 1 repair pass)

    loop Each claim × linked passage (isolated context)
        API->>LLM: Verify claim against single verbatim passage
        Note over API: Drop any quote not verbatim in passage_text
        API->>DB: Append claim_evidence + deterministic status rollup
    end

    alt Material gaps detected (max 2 extra rounds)
        API->>Src: Deduplicated targeted follow-up search
        Note over API: Early stop on zero new evidence
    end

    API->>DB: Save versioned structured report (same-session IDs validated)
    API-->>FE: SSE: report.generated & session.completed

    Student->>FE: Click any factual claim block in report
    FE->>API: GET /api/v1/claims/{claim_id}
    API-->>FE: Verbatim passages, validated quotes, caveats & rationale
```

### Session lifecycle state machine

The workflow state machine lives in [`backend/app/services/state_machine.py`](backend/app/services/state_machine.py). Invalid transitions raise `ConflictError` (`invalid_state_transition`), duplicate starts are blocked by `active_run_id`, and cancellation is cooperative for active runs.

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> planning
    planning --> awaiting_approval
    awaiting_approval --> planning: regenerate / edit
    awaiting_approval --> searching: explicit plan approval
    searching --> extracting
    extracting --> verifying
    verifying --> gap_searching: material gaps found
    verifying --> generating_report: no gaps / skip
    gap_searching --> extracting: new evidence found (r1–r2)
    gap_searching --> verifying
    gap_searching --> generating_report: early stop or r2 cap reached
    generating_report --> completed

    draft --> failed
    planning --> failed
    awaiting_approval --> failed
    searching --> failed
    extracting --> failed
    verifying --> failed
    gap_searching --> failed
    generating_report --> failed

    draft --> cancelled
    planning --> cancelled
    awaiting_approval --> cancelled
    searching --> cancelled
    extracting --> cancelled
    verifying --> cancelled
    gap_searching --> cancelled
    generating_report --> cancelled

    completed --> [*]
    failed --> [*]
    cancelled --> [*]
```

### Deterministic verification status policy

Aggregate claim status is **never** guessed freehand by an LLM. `compute_aggregate_status()` in [`backend/app/services/verification.py`](backend/app/services/verification.py) computes it deterministically from the latest passage-level relations (`supports`, `contradicts`, `mentions_only`, `unrelated`, `unclear`):

```mermaid
flowchart TB
    Start["Passage-level verdicts<br/>(latest record per passage_id)"] --> Fail{"Verifier failed or<br/>no passages yet?"}
    Fail -->|"yes"| NR1["needs_review<br/>(incomplete / pending)"]
    Fail -->|"no"| Both{"supports > 0 AND<br/>contradicts > 0?"}
    Both -->|"yes"| DISP["disputed<br/>(conflict preserved)"]
    Both -->|"no"| Sup{"supports > 0?"}
    Sup -->|"yes"| SUP["supported"]
    Sup -->|"no"| Con{"contradicts > 0?"}
    Con -->|"yes"| CON["contradicted"]
    Con -->|"no"| Unc{"unclear > 0?"}
    Unc -->|"yes"| NR2["needs_review<br/>(unclear evidence)"]
    Unc -->|"no"| UNS["unsupported<br/>(mentions_only / unrelated only)"]
    style SUP fill:#16241b,stroke:#22c55e,color:#fff
    style DISP fill:#2a1f14,stroke:#e35b35,color:#fff
    style CON fill:#2a1a1a,stroke:#ef4444,color:#fff
    style NR1 fill:#1e1b4b,stroke:#818cf8,color:#fff
    style NR2 fill:#1e1b4b,stroke:#818cf8,color:#fff
    style UNS fill:#2a1a1a,stroke:#ef4444,color:#fff
```

Every computed status carries the explicit scope caveat: *"Status reflects collected source passages only; does not guarantee universal truth."*

### Bounded evidence-gap search loop

Implemented in [`backend/app/services/gap_search.py`](backend/app/services/gap_search.py) with hard cap `MAX_GAP_SEARCH_ROUNDS = 2`:

```mermaid
flowchart LR
    R0["Round 0<br/>initial search + verify"] --> Detect["Detect material gaps:<br/>missing_passages · unsupported_claim<br/>disputed_claim · abstract_or_snippet_only"]
    Detect --> HasGaps{"Gaps found?"}
    HasGaps -->|"no"| Stop0["Stop: no_gaps_detected"]
    HasGaps -->|"yes"| Cap{"round < 2?"}
    Cap -->|"no"| StopCap["Stop: round_limit_reached"]
    Cap -->|"yes"| Dedupe["Suppress duplicate queries<br/>(case-insensitive norm)"]
    Dedupe --> Exec["Execute targeted follow-up<br/>(Round 1 or Round 2)"]
    Exec --> NewEv{"New sources or<br/>passages added?"}
    NewEv -->|"no"| StopNone["Stop: no_new_evidence"]
    NewEv -->|"yes"| Reverify["Extract & re-verify<br/>with updated evidence"]
    Reverify --> Detect
    Stop0 & StopCap & StopNone --> Report["Generate report with<br/>unresolved gaps listed"]
    style StopCap fill:#2a1f14,stroke:#e35b35,color:#fff
    style StopNone fill:#2a1f14,stroke:#e35b35,color:#fff
    style Report fill:#16241b,stroke:#22c55e,color:#fff
```

### Stable-ID evidence chain

Clicking any claim in the report or follow-up Q&A **always** resolves through this strict database chain — enforced with composite same-session foreign-key guards in Alembic migration `0002_domain_schema.py`:

```text
session_id
  └── sub_question_id
       └── source_id          (access_status: full_text_accessible | abstract_only | metadata_only | inaccessible)
            └── passage_id    (verbatim text + page/section/offset locators + pgvector embedding)
                 └── claim_id (atomic claim + qualifiers + deterministic aggregate status)
                      └── claim_evidence_id  (append-only verdict + validated verbatim quote + rationale)
                           └── report_block.claim_id
```

---

## Architecture

### Runtime topology

```mermaid
flowchart TB
    Browser["Student Browser<br/>http://localhost:5173"]

    subgraph Local["Local / Deployed Stack"]
        FE["React 19 + Vite 6<br/>TanStack Query · Tailwind v4"]
        API["FastAPI Backend<br/>http://localhost:8000<br/>REST + SSE (/api/v1)"]
        PG[("PostgreSQL 16 + pgvector<br/>11 tables · Docker Compose")]
    end

    subgraph External["External APIs (configured via .env)"]
        Arxiv["arXiv API"]
        S2["Semantic Scholar API"]
        Tavily["Tavily Web Search"]
        Gemini["Gemini LLM & Embeddings"]
    end

    Eval["Python Evaluation Harness<br/>(evaluation/)"]

    Browser --> FE
    FE <-->|"REST + SSE<br/>X-Accel-Buffering: no"| API
    Eval -->|"Public REST APIs only"| API
    API <--> PG
    API --> Arxiv & S2 & Tavily
    API --> Gemini
```

### Logical components

```mermaid
flowchart LR
    subgraph Frontend["frontend/src/"]
        Home["research-home"]
        PlanUI["plan-review"]
        SrcUI["sources · passages"]
        ClaimUI["claims · verification"]
        GapUI["gaps · progress (SSE)"]
        RepUI["report · evidence-inspector"]
        FUUI["follow-up · export.md"]
    end

    subgraph Backend["backend/app/"]
        Routes["api/routes/<br/>8 route modules · 15 ops"]
        Core["core/<br/>config · enums · errors<br/>logging · security (SSRF)"]
        Svc["services/<br/>planner · search · fetch · parse<br/>chunk · retrieval · claims<br/>verification · gap · report · workflow"]
        Prov["providers/<br/>arxiv · semantic_scholar<br/>web_search · llm (Gemini)"]
        Prompts["prompts/<br/>versioned planner, extraction<br/>& verification templates"]
        DB["db/models/<br/>session · evidence · output<br/>Alembic + pgvector"]
    end

    Frontend <-->|"contracts/openapi.json"| Routes
    Routes --> Svc
    Svc --> Prov & Prompts & DB
    Core -.-> Routes & Svc
```

---

## Core guarantees & safety invariants

These guarantees are enforced in backend code and covered by unit, integration, and security tests:

| ID | Guarantee | How it is enforced |
|---|---|---|
| **G1** | **Human-in-the-loop gate** | `claim_workflow_run()` refuses to start search unless `status == awaiting_approval` and `active_run_id` is empty. |
| **G2** | **Verbatim quotes only** | `validate_exact_quote()` drops any verifier quote that does not match verbatim inside stored `passage_text`. |
| **G3** | **Deterministic claim statuses** | `compute_aggregate_status()` maps relations to `supported`, `contradicted`, `unsupported`, `disputed`, or `needs_review` — no freeform LLM labels. |
| **G4** | **Strict same-session ID integrity** | Composite foreign keys + `validate_report_references()` block cross-session or hallucinated `claim_id` / `source_id` references. |
| **G5** | **Bounded search & fetch** | Hard cap of `MAX_GAP_SEARCH_ROUNDS = 2`, early stop on zero new evidence, per-session source cap, redirect limit, and `MAX_FETCH_BYTES`. |
| **G6** | **SSRF-safe document fetching** | `validate_safe_url()` allows only `http`/`https` without embedded credentials and blocks loopback, private, link-local, metadata, multicast, and reserved IPs. |
| **G7** | **Prompt-injection isolation** | Untrusted passage text is wrapped in explicit delimiters as untrusted data inside verification prompts (tested in `test_phase12_integration.py`). |
| **G8** | **Append-only verification history** | New verification passes append rows to `claim_evidence` rather than overwriting earlier evidence records. |
| **G9** | **No secret leakage or wildcard CORS** | `Settings` rejects `*` in `CORS_ALLOWED_ORIGINS`; API keys live strictly in backend env vars and never reach `frontend/`. |
| **G10** | **Honest access & mock framing** | Paywalled/abstract sources carry explicit badges; mock mode always renders a visible **Demo / Mock Mode** label. |

---

## API surface (`/api/v1`)

All endpoints match [`contracts/openapi.json`](contracts/openapi.json) and [`docs/api-contract.md`](docs/api-contract.md).

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Backend & database connectivity check |
| `POST` | `/api/v1/sessions` | Create a new research session and generate initial plan |
| `GET` | `/api/v1/sessions/{session_id}` | Fetch session state, stage, and metadata |
| `GET` | `/api/v1/sessions/{session_id}/plan` | Fetch current versioned research plan |
| `PUT` | `/api/v1/sessions/{session_id}/plan` | Save sub-question edits and create next plan version |
| `POST` | `/api/v1/sessions/{session_id}/approve-plan` | Approve plan and launch bounded workflow orchestrator |
| `POST` | `/api/v1/sessions/{session_id}/cancel` | Cancel an active or pending session cooperatively |
| `GET` | `/api/v1/sessions/{session_id}/events` | SSE progress stream (`14` event types, `last_event_id` replay) |
| `GET` | `/api/v1/sessions/{session_id}/sources` | List discovered sources, search runs & access labels |
| `GET` | `/api/v1/sessions/{session_id}/sources/{source_id}/passages` | List stored verbatim passages and locators |
| `GET` | `/api/v1/sessions/{session_id}/claims` | List extracted claims and aggregate verification statuses |
| `GET` | `/api/v1/claims/{claim_id}` | Evidence Inspector payload (all evidence items & quotes) |
| `GET` | `/api/v1/sessions/{session_id}/report` | Fetch versioned structured report & references |
| `POST` | `/api/v1/sessions/{session_id}/follow-ups` | Session-scoped grounded follow-up Q&A *(P1)* |
| `GET` | `/api/v1/sessions/{session_id}/export.md` | Download report as Markdown *(P1)* |

**Exact SSE event types (`14`):** `session.created`, `plan.generated`, `plan.approved`, `search.started`, `search.completed`, `source.added`, `passage.extracted`, `claim.extracted`, `claim.verified`, `gap_search.started`, `gap_search.completed`, `report.generated`, `session.completed`, `session.failed`.

---

## Judge demo walkthrough

The recommended **2–3 minute demo flow** ([`scripts/demo/demo-script.md`](scripts/demo/demo-script.md)) showcases the full loop on the RAG vs. fine-tuning question:

```mermaid
flowchart LR
    D1["1 · Research Home<br/>Submit RAG vs.<br/>Fine-Tuning question"] --> D2["2 · Plan Review<br/>Edit sub-question,<br/>save & approve"]
    D2 --> D3["3 · Live Progress<br/>Named SSE stages +<br/>access badges"]
    D3 --> D4["4 · Final Report<br/>Structured sections +<br/>gaps & limitations"]
    D4 --> D5["5 · Evidence Inspector<br/>Click claim_id for<br/>verbatim passage"]
    D5 --> D6["6 · Disputed / Caveat<br/>Show conflict or<br/>abstract_only warning"]
    D6 --> D7["7 · Eval Harness<br/>Honest metrics,<br/>zero fabricated scores"]
    style D2 fill:#1e1b4b,stroke:#818cf8,color:#fff
    style D5 fill:#16241b,stroke:#22c55e,color:#fff
    style D6 fill:#2a1f14,stroke:#e35b35,color:#fff
```

Run the preflight check before presenting or recording:

```powershell
.\scripts\demo\preflight.ps1
```

---

## Run it yourself

### Prerequisites

| Tool | Version | Used for |
|---|---|---|
| Docker (with Compose v2) | recent | Local PostgreSQL 16 + `pgvector` database |
| Python | 3.11+ (Docker image uses 3.12) | FastAPI backend & evaluation harness |
| Node.js + npm | 20+ | React 19 + Vite 6 frontend |
| API keys | — | `GEMINI_API_KEY` (LLM & embeddings), `TAVILY_API_KEY` (web search), optional `SEMANTIC_SCHOLAR_API_KEY` |

### 1. Environment & PostgreSQL (`pgvector`)

```powershell
git clone https://github.com/MitanshuVerma/Autonomous-Research-Analyst.git
cd Autonomous-Research-Analyst

Copy-Item .env.example .env
# Edit .env with real POSTGRES_PASSWORD, DATABASE_URL, GEMINI_API_KEY, and TAVILY_API_KEY.
# Never commit .env.

docker compose up -d postgres
```

### 2. Backend (`backend/`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -e . aiosqlite pytest pytest-asyncio ruff

# Run database migrations
.\.venv\Scripts\alembic upgrade head

# Start FastAPI server (http://localhost:8000)
.\.venv\Scripts\uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Or build the production container using [`backend/Dockerfile`](backend/Dockerfile).

### 3. Frontend (`frontend/`)

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local   # optional; defaults to http://localhost:8000
npm run dev                         # http://localhost:5173
```

| Public frontend env var | Default | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend base URL (never put secrets here) |
| `VITE_USE_MOCK_API` | `false` | Opt-in labeled **Demo / Mock Mode** without a live backend |

---

## Testing, verification & evaluation

### Backend lint & test suite (zero live API keys required)

```powershell
cd backend
.\.venv\Scripts\ruff check app
.\.venv\Scripts\pytest
```

Covers Phases 1–12 including state transitions, SSRF blocking, quote validation, gap-search 2-round cap, SSE replay, prompt-injection isolation, end-to-end mocked pipeline execution, and no-secret-leakage checks.

### Frontend checks & E2E flow test

```powershell
cd frontend
npm run format:check
npm run lint
npm run typecheck
npm run build
npm test
```

### Independent evaluation harness (`evaluation/`)

Compares a fair unverified cited-report baseline against Veritas using **public REST APIs only**:

```powershell
python -m unittest evaluation/test_calculate_metrics.py
python evaluation/run_baseline.py --questions evaluation/dataset/questions.json --out evaluation/results/baseline_v1.jsonl --manual-input <path>
python evaluation/run_veritas.py --api-base-url http://localhost:8000 --session-ids <session_id> --out evaluation/results/veritas_v1.jsonl
python evaluation/calculate_metrics.py --gold <annotated_items.jsonl> --predictions evaluation/results/veritas_v1.jsonl --out evaluation/results/metrics_veritas_v1.json
```

See [`evaluation/README.md`](evaluation/README.md) and [`evaluation/annotation_guide.md`](evaluation/annotation_guide.md) for schema details, blind annotation rules, and metric formulas.

---

## Repository layout

```text
Autonomous-Research-Analyst/
├── backend/
│   ├── Dockerfile                 # Production Python 3.12 non-root image
│   ├── pyproject.toml             # Dependencies, ruff & pytest config
│   └── app/
│       ├── api/routes/            # health, sessions, plans, sources, claims, events, reports, follow_ups
│       ├── core/                  # config, enums, errors, logging, SSRF security
│       ├── db/                    # async session, 11 ORM models, Alembic migrations (pgvector)
│       ├── prompts/               # versioned planner, claim extraction & verification prompts
│       ├── providers/             # arXiv, Semantic Scholar, Tavily web search, Gemini LLM
│       ├── schemas/               # Pydantic request/response contracts
│       ├── services/              # state machine, search, fetch, parse, chunk, retrieval,
│       │                          # claim extraction, verification, gap search, report, follow-up, workflow
│       └── tests/                 # test_phase1..11, test_phase12_integration, test_smoke
├── frontend/
│   └── src/
│       ├── api/                   # typed REST clients, SSE client, explicit mockStore.ts
│       ├── app/                   # App, providers, queryClient, router, EndToEndFlow.test.tsx
│       ├── components/            # ui/, layout/, feedback/, reactbits/ (Galaxy, BlurText, AnimatedContent)
│       ├── features/              # research-home, session, plan-review, sources, passages,
│       │                          # claims, verification, gaps, progress, report, evidence-inspector, follow-up
│       └── types/                 # strict TypeScript wire types matching contracts/openapi.json
├── evaluation/                    # baseline runner, Veritas runner, metric math & annotation guide
├── contracts/openapi.json         # Exported FastAPI OpenAPI specification
├── docs/                          # api-contract, design-direction, deployment-checklist, integration-status
├── scripts/demo/                  # demo-script.md & preflight.ps1
├── docker-compose.yml             # Local PostgreSQL 16 + pgvector
└── .env.example                   # Placeholder-only backend configuration template
```

---

## Tech stack

| Layer | Technology |
|---|---|
| Backend API | **FastAPI**, **Uvicorn**, **Pydantic v2**, **pydantic-settings** |
| ORM & Migrations | **SQLAlchemy 2.x (async)**, **asyncpg**, **Alembic** |
| Storage & Vector Search | **PostgreSQL 16** + **pgvector** (`11` relational/vector tables) |
| Document Processing | **httpx** (SSRF-safe fetcher), **pypdf**, **BeautifulSoup4** |
| LLM & Embeddings | **Gemini** (`gemini-2.5-flash`, `text-embedding-004`) via provider abstraction |
| Search Providers | **arXiv API**, **Semantic Scholar API**, **Tavily Web Search** |
| Frontend | **React 19**, **TypeScript 5.7 (strict)**, **Vite 6**, **React Router v7**, **TanStack Query v5** |
| Styling & Motion | **Tailwind CSS v4**, **Motion**, **GSAP**, **Lucide React**, **React Bits** |
| Testing & Quality | **pytest**, **pytest-asyncio**, **ruff**, **Vitest**, **Testing Library**, **ESLint**, **Prettier** |
| Evaluation | **Python** standard library (reproducible JSONL runners & metric math) |

---

## Known limits & honest framing

We state these limits openly rather than overclaiming:

- **Not universal truth.** *"Supported"* means supported by the **collected relevant passages**, not universally true or exhaustive across all published literature.
- **Source access boundaries.** Paywalled or restricted sources are labeled `abstract_only`, `metadata_only`, or `inaccessible`; Veritas never claims to have verified a full paper it could not lawfully read.
- **Bounded search.** Gap searches are hard-capped at `2` follow-up rounds after round `0`. Unresolved gaps remain visible in the final report.
- **No fabricated benchmark scores.** Starter rows in `evaluation/dataset/template_items.jsonl` are blank `pending_human_review` templates. Quantitative scores should only be reported after real human annotation.
- **Live screenshots pending.** Only genuine captures from a live integrated run will be added to this README.

---

## Roadmap

```mermaid
flowchart LR
    subgraph Now["Now: Live Demo & Evidence"]
        N1["End-to-end live run<br/>with real API keys"]
        N2["Real screenshots & GIF<br/>in README"]
        N3["Cloud deployment<br/>CORS + SSE buffering off"]
    end
    subgraph Next["Then: Benchmark & Rigor"]
        X1["Human-annotated<br/>claim-passage dataset"]
        X2["Baseline vs. Veritas<br/>macro F1 & traceability report"]
        X3["Additional providers<br/>CrossRef · PubMed · OpenAlex"]
    end
    subgraph Later["Later: Research Scale"]
        L1["Multi-user auth &<br/>saved library folders"]
        L2["Citation graph &<br/>retraction alerts"]
        L3["Export to BibTeX,<br/>LaTeX & Zotero"]
    end
    Now --> Next --> Later
```

| Horizon | Item | Why it matters |
|---|---|---|
| **Now** | Live hosted demo + real screenshots/GIF | Lets judges verify claim traceability directly in the browser |
| **Then** | Human-annotated benchmark (`evaluation/`) | Measures real precision, macro F1, contradiction recall & gap yield vs. baseline |
| | More open scholarly sources (CrossRef, PubMed, OpenAlex) | Broader discipline coverage beyond CS/AI preprints and web search |
| **Later** | Multi-user accounts, retraction checks & BibTeX/Zotero export | Fits directly into students' daily thesis and paper-writing workflows |

---

## Team

| | |
|---|---|
| **Hackathon** | **Cosmo Hacks 2026** |
| **Problem statement** | Standard AI research assistants attach plausible citations that may not actually support the written sentence, hide whether sources were full-text or abstract-only, and smooth over contradictions — forcing students to manually re-verify everything. |
| **Solution** | **Veritas Research** — a bounded, auditable AI research assistant with human plan approval, SSRF-safe ingestion, atomic claim extraction, verbatim passage quote validation, deterministic 5-status verification, and stable-ID evidence inspection. |
| **Mitanshu Verma** · [@MitanshuVerma](https://github.com/MitanshuVerma) · [mitanshu4806@gmail.com](mailto:mitanshu4806@gmail.com) | Frontend (`frontend/`), evaluation harness (`evaluation/`), docs (`docs/`), `README.md`, demo script (`scripts/demo/`) |
| **Sakar Arya** · [@sakararya43-web](https://github.com/sakararya43-web) · [sakararya43@gmail.com](mailto:sakararya43@gmail.com) | Backend (`backend/`), ingestion & verification pipeline, workflow orchestration, `docker-compose.yml`, `.env.example`, `contracts/openapi.json` |

---

## Further documentation

| Document | Purpose |
|---|---|
| [Backend README](backend/README.md) | Phase 0–13 backend summary, local setup & deployment notes |
| [API Contract](docs/api-contract.md) | Exact enums, REST endpoints & SSE wire contract |
| [OpenAPI Spec](contracts/openapi.json) | Exported FastAPI schema |
| [Design Direction](docs/design-direction.md) | UI & visual principles for the obsidian research workspace |
| [Deployment Checklist](docs/deployment-checklist.md) | Hosting, CORS & SSE proxy-buffering checklist |
| [Integration Status](docs/integration-status.md) | Integration gates between frontend & backend |
| [Evaluation README](evaluation/README.md) · [Annotation Guide](evaluation/annotation_guide.md) | Reproducible benchmark runners, dataset schema & blind labeling guide |
| [Demo Script](scripts/demo/demo-script.md) | 2–3 minute judge presentation walkthrough |

---

<div align="center">

<sub>Third-party UI credits: React Bits (`Galaxy`, `BlurText`, `AnimatedContent`), Motion, GSAP, Lucide React, Tailwind CSS, TanStack Query, React Router. Complete Cosmo Hacks 2026 event-specific AI-assistance and prior-work disclosures before final submission.</sub>

</div>
