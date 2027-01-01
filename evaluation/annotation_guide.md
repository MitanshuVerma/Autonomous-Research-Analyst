# Claim–Passage Annotation Guide

**Dataset schema:** `dataset/claim_passage_schema.json`  
**Version:** `1.0.0`

Use this guide when labeling `(claim_text, passage_text)` pairs for Veritas Research evaluation. Always judge the claim strictly against **what the provided passage actually says** — never use outside knowledge to upgrade an unsupported claim.

## 1. Exact relation labels

| Label | Definition |
|---|---|
| `supports` | The passage **directly supports** the claim within the passage's stated scope, conditions, and population. |
| `contradicts` | The passage **directly conflicts with** the claim (opposite direction, explicit refutation, or mutually exclusive finding within comparable scope). |
| `mentions_only` | The passage mentions the topic, entity, or method referenced by the claim, but does **not** establish or refute the specific proposition. |
| `unrelated` | The passage does **not** address the claim or its core subject. |
| `unclear` | Evidence in the passage is **ambiguous, incomplete, or too hedged/fragmented** to determine support or contradiction reliably. |

## 2. Edge-case rules

1. **Association vs. causation**
   - If a passage reports a correlation/association and the claim asserts causation (*"causes"*, *"guarantees"*, *"eliminates"*), do **not** label `supports`. Label `unclear` (or `contradicts` if the passage explicitly warns against a causal claim).
2. **Population or domain mismatch**
   - If a passage evaluates a narrow benchmark (e.g., open-domain Wikipedia QA) and the claim asserts universal enterprise validity (*"across all enterprise domains"*), do **not** label `supports`. Label `unclear` or `mentions_only` depending on how much of the claim overlaps; note `case_type: "scope_mismatch"`.
3. **Abstract-only sources**
   - Always record `access_status: "abstract_only"`. Judge only what is explicitly stated in the abstract. If the claim depends on methodology details, sample sizes, or failure modes absent from the abstract, label `unclear` or `mentions_only`. Never assume the uninspected full paper supports the claim.
4. **Overgeneralization**
   - If the passage states *"reduces hallucinations on task X relative to baseline Y"* and the claim says *"eliminates hallucinations"*, label `contradicts` (if residual errors are acknowledged) or `unclear` (if not); tag `case_type: "overgeneralized"`.
5. **Timeframe mismatch**
   - If a claim asserts a current/recent state (e.g., *"in 2025 enterprise deployments"*) and the passage reports an earlier benchmark with no claim about persistence over time, record `scope_mismatch` and downgrade to `unclear` or `mentions_only`.
6. **Terminology differences**
   - Treat clear, standard synonyms as equivalent (e.g., *"non-parametric memory"* and *"external retrieval index"* in RAG literature), provided the underlying proposition matches.
7. **Conflicting studies**
   - Label **each** `(claim, passage)` pair independently! Do not erase a `contradicts` label just because another passage in the same question supports the claim. Aggregate disagreement is expected and must be preserved.

## 3. Blind review & adjudication

- **Hide model predictions** during initial human labeling whenever practical.
- When two reviewers independently annotate a row:
  - Preserve **every** reviewer's initial label in `original_labels` (`[{"reviewer": "...", "label": "...", "notes": "..."}]`).
  - Record disagreements explicitly in `disagreement_note`.
  - Store the final consensus in `adjudicated_label` alongside `adjudicated_by`.
- Never delete original labels after adjudication.
- Never tune prompts on `eval` split examples and report those results as held-out scores.
