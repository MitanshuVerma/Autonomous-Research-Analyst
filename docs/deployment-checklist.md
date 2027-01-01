# Frontend Deployment & Coordination Checklist

Owner: **Mitanshu** (frontend hosting & configuration).  
Coordinated with: **Sakar** (backend hosting, DB/pgvector, migrations, CORS, secrets).

## 1. Environment variables (public only)

- [ ] Set `VITE_API_BASE_URL` to the deployed HTTPS backend origin (e.g., `https://api.<domain>`).
- [ ] Confirm `VITE_USE_MOCK_API` is **`false`** (or unset) in production builds.
- [ ] Verify **no** LLM keys, search provider keys, or database credentials appear in any `VITE_*` variable or frontend bundle.

## 2. Hosting & SPA routing

- [ ] Select static hosting (e.g., Vercel, Netlify, or Cloudflare Pages).
- [ ] Build command: `npm run build` inside `frontend/`.
- [ ] Output directory: `frontend/dist`.
- [ ] Configure SPA fallback rewrite (`/* -> /index.html` with HTTP `200`) so deep links like `/sessions/:sessionId/report` reload cleanly without 404s.

## 3. Coordination with Sakar (backend)

- [ ] Confirm backend CORS `allow_origins` includes the exact deployed frontend origin (no wildcard `*` with credentials).
- [ ] Confirm reverse proxy / host disables buffering for SSE (`GET /api/v1/sessions/{id}/events`, `text/event-stream`) and allows long-lived connections.
- [ ] Confirm hosted PostgreSQL has `pgvector` enabled and Alembic migrations have run cleanly.
- [ ] Confirm `/api/v1/health` responds `200 OK` from a clean browser.

## 4. Clean-browser smoke test

- [ ] Open deployed frontend in an incognito/clean browser window.
- [ ] Confirm sidebar footer reports **API ready**.
- [ ] Create a research session, inspect & edit the plan, approve it.
- [ ] Verify SSE live progress streams without buffering or invented percentages.
- [ ] Verify Sources, Passages, Claims, Verification, Gaps, Report, Evidence Inspector, Follow-up Q&A, and Markdown export.
- [ ] Refresh directly on `/sessions/<real-id>/report` and confirm state reloads cleanly.
