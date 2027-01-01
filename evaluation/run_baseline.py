"""Fair unverified cited-report baseline runner for Veritas Research evaluation.

Uses the exact same question/source/passage set as Veritas when provided, records
model/provider/generation settings, and outputs versioned JSONL. Does NOT import
private backend modules and does NOT fabricate results.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_questions(path: Path) -> tuple[str, list[dict[str, Any]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return str(data.get("dataset_version", "unknown")), list(data.get("questions", []))


def call_baseline_endpoint(
    endpoint: str, question: dict[str, Any], model: str | None, timeout: int
) -> dict[str, Any]:
    payload = {
        "question_id": question["id"],
        "question": question["question"],
        "model": model,
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run or ingest fair cited-report baseline outputs.")
    parser.add_argument("--questions", type=Path, default=Path("evaluation/dataset/questions.json"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--api-endpoint", type=str, default=None, help="Live baseline HTTP endpoint.")
    parser.add_argument(
        "--manual-input",
        type=Path,
        default=None,
        help="Path to manually produced baseline JSONL (explicitly tagged as manual).",
    )
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--provider", type=str, default=None)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()

    if not args.api_endpoint and not args.manual_input:
        print(
            "Error: specify either --api-endpoint (automated run) or --manual-input "
            "(explicitly labeled manual baseline). Refusing to fabricate baseline output.",
            file=sys.stderr,
        )
        return 2

    dataset_version, questions = load_questions(args.questions)
    rows: list[dict[str, Any]] = []

    if args.manual_input:
        for line in args.manual_input.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            record = json.loads(stripped)
            record.update(
                {
                    "runner": "baseline_manual",
                    "is_manual_baseline": True,
                    "dataset_version": dataset_version,
                    "model_name": record.get("model_name") or args.model,
                    "provider": record.get("provider") or args.provider,
                    "recorded_at": utc_now_iso(),
                }
            )
            rows.append(record)
    else:
        for question in questions:
            try:
                response = call_baseline_endpoint(args.api_endpoint, question, args.model, args.timeout)
                rows.append(
                    {
                        "runner": "baseline_automated",
                        "is_manual_baseline": False,
                        "dataset_version": dataset_version,
                        "question_id": question["id"],
                        "question": question["question"],
                        "model_name": response.get("model_name") or args.model,
                        "provider": response.get("provider") or args.provider,
                        "generation_settings": response.get("generation_settings"),
                        "claims": response.get("claims", []),
                        "report_blocks": response.get("report_blocks", []),
                        "sources": response.get("sources", []),
                        "recorded_at": utc_now_iso(),
                    }
                )
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                rows.append(
                    {
                        "runner": "baseline_automated",
                        "is_manual_baseline": False,
                        "dataset_version": dataset_version,
                        "question_id": question["id"],
                        "question": question["question"],
                        "error": str(exc),
                        "recorded_at": utc_now_iso(),
                    }
                )

    write_jsonl(args.out, rows)
    print(f"Wrote {len(rows)} baseline records to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
