# Integration Status (`main` ↔ `sakar`)

Last updated: 2027-01-01.

- **Frontend / evaluation / docs / demo (`main`):** Phases 0–13 complete (`frontend/`, `evaluation/`, `docs/`, `README.md`, `scripts/demo/`).
- **Backend (`sakar` branch):** Phases 0–6 pushed on `origin/sakar` (`d88b68e`). Phases 7–13 remaining.

## Integration gates

| Gate | Sakar (Backend) | Mitanshu (Frontend / Eval) | Status |
|---|---|---|---|
| **Gate A — Skeleton** | Health API, DB, initial OpenAPI, CORS | Vite app, layout, typed API client | Ready to test once merged |
| **Gate B — Planning** | Session & plan APIs, exact enums | Research home & editable plan review | Ready to test once merged |
| **Gate C — Sources** | Provider, source, & passage APIs | Source list, filters, verbatim passage drawer | Ready to test once merged |
| **Gate D — Claims** | Claim extraction (done) + verification (Phase 7) | Claims list & verification breakdown UI | Claim extraction ready; awaiting Phase 7 |
| **Gate E — Report** | Structured report with stable `claim_id`s (Phase 9) | Report view & Evidence Inspector drawer | Frontend ready; awaiting Phase 9 |
| **Gate F — Progress** | Workflow orchestrator & SSE stream (Phase 10) | Live SSE progress + reconnect/sync UI | Frontend ready; awaiting Phase 10 |
| **Gate G — Quality** | Stable APIs & persisted IDs for evaluation | `evaluation/` runners, guide, metrics, E2E test | Harness ready; awaiting live data |
| **Gate H — Release** | Deployed backend + clean health | Frontend deploy, README, docs, demo script | Checklist & script ready; awaiting deploy |

## Alignment checks before merging `sakar` into `main`

1. Compare Sakar's exported `contracts/openapi.json` against `frontend/src/types/*.ts`.
2. Confirm exact enum wire values (`lowercase snake_case`) match `frontend/src/types/api.ts`.
3. Confirm error payloads map cleanly in `frontend/src/api/client.ts`.
4. Confirm SSE event names and `last_event_id` query resume match `frontend/src/api/events.ts`.
5. Confirm `GET /api/v1/sessions/{id}/export.md` sets `Content-Type: text/markdown` and `Content-Disposition`.
