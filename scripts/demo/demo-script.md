# Veritas Research — 2–3 Minute Demo Script

## Canonical demo question

> “When is retrieval-augmented generation (RAG) preferable to fine-tuning for enterprise question answering, and what trade-offs should a team consider?”

## Suggested sequence (2–3 minutes)

1. **Team division (10s):** Briefly state ownership if required (Mitanshu: frontend, evaluation harness, docs, demo; Sakar: backend, ingestion, verification, workflow).
2. **The student problem (15s):** Explain that in AI research tools, **a citation does not guarantee that the source actually supports the sentence**. Veritas Research verifies claims against exact stored passages and keeps uncertainty visible.
3. **Submit question (15s):** Paste or click the example question on the Research Home screen and click **Create research plan**.
4. **Edit & approve plan (20s):** Show the generated sub-questions, make a small edit to one sub-question, save via `PUT`, and click **Approve plan** — emphasizing that searches start *only* after approval.
5. **Genuine progress & sources (25s):** Show named SSE stages (no fake percentages), partial provider-failure transparency if present, and source access badges (`Full text`, `Abstract only`, `Metadata only`). Mention bounded gap search (round `0` + max `2` follow-up rounds).
6. **Open final report (15s):** Switch to the **Report** tab showing executive summary, scope/method, findings, agreements/disagreements, gaps/limitations, conclusion, and references.
7. **Core demo action — Evidence Inspector (30s):** Click a factual claim block. Show that Veritas looks up evidence strictly by stable `claim_id` and displays the exact verbatim stored passage, locator, access caveat, and verifier rationale.
8. **Show disagreement or uncertainty (15s):** Open a **Disputed**, **Unsupported**, or **Abstract only** example so judges see Veritas preserves contradictions and refuses to overclaim.
9. **Evaluation & honesty (15s):** Mention the reproducible `evaluation/` harness (`annotation_guide.md`, fair baseline, macro F1, traceability, contradiction recall) — explicitly state dataset size and limitations. Never quote fabricated scores.
10. **Closing line (5s):** *“Every important claim is traceable to the exact passage checked — and uncertainty stays visible.”*

## Reliability & backup rules

- Run `.\scripts\demo\preflight.ps1` before presenting or recording.
- Pre-run the main question once beforehand and keep the completed session ID bookmarked as a fallback.
- Keep a short local backup recording ready in case live search providers rate-limit or time out.
- **Never** present cached, preloaded, or mock-mode data as a live search — label any fallback clearly.
- Confirm every displayed citation link opens the correct real source before recording.
