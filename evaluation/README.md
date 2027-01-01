# Veritas Research Evaluation Harness

This directory contains the independent, reproducible evaluation suite comparing a fair unverified cited-report baseline against Veritas Research's claim-level passage verification workflow.

> **Honesty rule:** No fabricated sources, fake human annotations, or synthetic benchmark scores belong in this repository. All starter items in `dataset/template_items.jsonl` carry `"annotation_status": "pending_human_review"` and must be populated from real retrieved sources and reviewed by humans before reporting metrics.

## Directory layout

```text
evaluation/
├── annotation_guide.md         # Exact relation definitions and edge-case rules
├── dataset/
│   ├── questions.json          # 12 student academic/technical questions (starts with demo question)
│   ├── claim_passage_schema.json
│   └── template_items.jsonl    # Blank annotation template (no fabricated labels)
├── results/                    # Versioned run outputs (JSON/JSONL)
├── run_baseline.py             # Fair unverified baseline runner
├── run_veritas.py              # Veritas API evaluation runner
├── calculate_metrics.py        # Computes traceability, precision, macro F1, recall, unsupported rate, gap yield
└── test_calculate_metrics.py   # Unit tests for metric formulas and edge cases
```

## Workflow

1. **Select questions** from `dataset/questions.json` (respecting `dev` vs. `eval` split; disclose if prompts were tuned on `dev`).
2. **Collect real sources & passages** and populate claim–passage JSONL rows following `dataset/claim_passage_schema.json` and `annotation_guide.md`.
   - Hide model predictions during initial human annotation whenever practical.
   - Where two reviewers annotate the same row, preserve both `original_labels` and `adjudicated_label`.
3. **Run the baseline** (same question and, where possible, same source/passage set):
   ```powershell
   python evaluation/run_baseline.py --questions evaluation/dataset/questions.json --out evaluation/results/baseline_v1.jsonl --manual-input path/to/manual_baseline.jsonl
   ```
   Or pass `--api-endpoint http://localhost:8000/api/v1/baseline` if a live baseline endpoint is available.
4. **Run Veritas** against a running backend (uses public REST APIs only — never imports private backend modules):
   ```powershell
   python evaluation/run_veritas.py --api-base-url http://localhost:8000 --session-ids <id1> <id2> --out evaluation/results/veritas_v1.jsonl
   ```
5. **Calculate metrics**:
   ```powershell
   python evaluation/calculate_metrics.py --gold path/to/annotated_items.jsonl --predictions evaluation/results/veritas_v1.jsonl --out evaluation/results/metrics_veritas_v1.json
   ```
6. **Verify metric math**:
   ```powershell
   python -m unittest evaluation/test_calculate_metrics.py
   ```

## Limitations

- Small student-scale datasets (10–20 questions) measure directional evidence traceability and verification behavior, not broad statistical superiority across all academic domains.
- Never report metrics tuned on the same `dev` rows without explicitly labeling them as development-set results.
