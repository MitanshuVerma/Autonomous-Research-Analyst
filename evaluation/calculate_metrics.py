"""Reproducible metric calculator for Veritas Research evaluation.

Computes:
- evidence_traceability_rate
- citation_support_precision
- verification_macro_f1 (across all 5 exact relation labels)
- contradiction_detection_recall
- unsupported_claim_rate
- gap_search_yield
- human_review_time_seconds (only reported when actually measured)

Every metric records formula, numerator, denominator, and value (null when
denominator is 0 — never fabricates a score).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

RELATION_LABELS = ("supports", "contradicts", "mentions_only", "unrelated", "unclear")


def ratio_metric(name: str, formula: str, numerator: int | float, denominator: int | float) -> dict[str, Any]:
    return {
        "metric": name,
        "formula": formula,
        "numerator": numerator,
        "denominator": denominator,
        "value": round(numerator / denominator, 4) if denominator > 0 else None,
    }


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped:
            rows.append(json.loads(stripped))
    return rows


def compute_macro_f1(pairs: list[tuple[str, str]]) -> dict[str, Any]:
    """Computes macro-averaged F1 across the 5 exact relation labels present in gold/pred."""
    per_label: dict[str, dict[str, Any]] = {}
    f1_scores: list[float] = []

    for label in RELATION_LABELS:
        tp = sum(1 for gold, pred in pairs if gold == label and pred == label)
        fp = sum(1 for gold, pred in pairs if gold != label and pred == label)
        fn = sum(1 for gold, pred in pairs if gold == label and pred != label)
        support = tp + fn
        if support == 0 and fp == 0:
            per_label[label] = {"tp": tp, "fp": fp, "fn": fn, "f1": None}
            continue
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        per_label[label] = {"tp": tp, "fp": fp, "fn": fn, "f1": round(f1, 4)}
        f1_scores.append(f1)

    return {
        "metric": "verification_macro_f1",
        "formula": "mean(F1_label) across labels present in gold or predictions",
        "value": round(sum(f1_scores) / len(f1_scores), 4) if f1_scores else None,
        "labels_evaluated": len(f1_scores),
        "per_label": per_label,
    }


def calculate_metrics(
    gold_items: list[dict[str, Any]],
    prediction_rows: list[dict[str, Any]],
    dataset_version: str = "1.0.0",
) -> dict[str, Any]:
    # Build lookup of gold adjudicated labels keyed by item_id (skip unreviewed rows)
    gold_by_id: dict[str, dict[str, Any]] = {}
    review_times: list[float] = []
    for item in gold_items:
        item_id = item.get("item_id")
        label = item.get("adjudicated_label")
        if item_id and label in RELATION_LABELS:
            gold_by_id[str(item_id)] = item
        rt = item.get("review_time_seconds")
        if isinstance(rt, (int, float)) and rt >= 0:
            review_times.append(float(rt))

    # Extract predicted relation pairs keyed by item_id when available
    relation_pairs: list[tuple[str, str]] = []
    cited_support_correct = 0
    cited_support_total = 0

    total_report_claims = 0
    traceable_report_claims = 0
    unsupported_report_claims = 0

    gap_new_useful_sources = 0
    gap_rounds_run = 0

    for row in prediction_rows:
        # Optional direct item-level relation predictions
        for pred in row.get("relation_predictions", []):
            item_id = str(pred.get("item_id", ""))
            pred_label = pred.get("predicted_label")
            if item_id in gold_by_id and pred_label in RELATION_LABELS:
                gold_label = str(gold_by_id[item_id]["adjudicated_label"])
                relation_pairs.append((gold_label, pred_label))
                if pred_label == "supports":
                    cited_support_total += 1
                    if gold_label == "supports":
                        cited_support_correct += 1

        # Report-level claim traceability & unsupported rate
        report = row.get("report") or {}
        for section in report.get("sections", []):
            for block in section.get("blocks", []):
                if block.get("block_type") != "claim":
                    continue
                total_report_claims += 1
                if block.get("claim_id"):
                    traceable_report_claims += 1
                if block.get("claim_status") == "unsupported":
                    unsupported_report_claims += 1

        # Fallback if a baseline row uses flat report_blocks list
        for block in row.get("report_blocks", []):
            if block.get("block_type") != "claim":
                continue
            total_report_claims += 1
            if block.get("claim_id") and block.get("passage_id"):
                traceable_report_claims += 1
            if block.get("claim_status") == "unsupported":
                unsupported_report_claims += 1

        # Gap-search yield
        gap_summary = row.get("gap_search_summary") or {}
        for rnd in gap_summary.get("rounds", []):
            if rnd.get("round_number", 0) > 0:
                gap_rounds_run += 1
                new_sources = rnd.get("new_sources_found")
                if isinstance(new_sources, (int, float)):
                    gap_new_useful_sources += int(new_sources)

    contradiction_tp = sum(
        1 for gold, pred in relation_pairs if gold == "contradicts" and pred == "contradicts"
    )
    contradiction_gold = sum(1 for gold, _pred in relation_pairs if gold == "contradicts")

    return {
        "dataset_version": dataset_version,
        "gold_items_evaluated": len(gold_by_id),
        "relation_pairs_matched": len(relation_pairs),
        "metrics": {
            "evidence_traceability_rate": ratio_metric(
                "evidence_traceability_rate",
                "traceable_report_claims / total_report_claims",
                traceable_report_claims,
                total_report_claims,
            ),
            "citation_support_precision": ratio_metric(
                "citation_support_precision",
                "true_supports / predicted_supports",
                cited_support_correct,
                cited_support_total,
            ),
            "verification_macro_f1": compute_macro_f1(relation_pairs),
            "contradiction_detection_recall": ratio_metric(
                "contradiction_detection_recall",
                "predicted_contradicts_when_gold_contradicts / gold_contradicts",
                contradiction_tp,
                contradiction_gold,
            ),
            "unsupported_claim_rate": ratio_metric(
                "unsupported_claim_rate",
                "unsupported_report_claims / total_report_claims",
                unsupported_report_claims,
                total_report_claims,
            ),
            "gap_search_yield": ratio_metric(
                "gap_search_yield",
                "new_sources_found_in_follow_up_rounds / follow_up_rounds_run",
                gap_new_useful_sources,
                gap_rounds_run,
            ),
            "human_review_time_seconds": (
                {
                    "metric": "human_review_time_seconds",
                    "formula": "mean(measured review_time_seconds)",
                    "sample_size": len(review_times),
                    "value": round(sum(review_times) / len(review_times), 2),
                }
                if review_times
                else {
                    "metric": "human_review_time_seconds",
                    "formula": "mean(measured review_time_seconds)",
                    "sample_size": 0,
                    "value": None,
                    "note": "Not reported because no human review timings were measured.",
                }
            ),
        },
        "limitations": [
            "Results apply strictly to the annotated items matched by item_id.",
            "Do not overstate conclusions from small student-scale evaluation sets.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Calculate Veritas evaluation metrics.")
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--dataset-version", type=str, default="1.0.0")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    result = calculate_metrics(
        gold_items=load_jsonl(args.gold),
        prediction_rows=load_jsonl(args.predictions),
        dataset_version=args.dataset_version,
    )
    rendered = json.dumps(result, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered + "\n", encoding="utf-8")
        print(f"Wrote metrics to {args.out}")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
