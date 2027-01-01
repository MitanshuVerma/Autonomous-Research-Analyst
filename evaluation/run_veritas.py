"""Veritas Research evaluation runner.

Consumes stable public REST endpoints from Sakar's backend only — never imports
private backend modules. Captures claims, evidence relations, aggregate statuses,
report blocks, source IDs, passage IDs, and gap-search metadata into versioned JSONL.
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def fetch_json(url: str, timeout: int = 30) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def collect_session_snapshot(api_base_url: str, session_id: str, timeout: int) -> dict[str, Any]:
    base = api_base_url.rstrip("/")
    session = fetch_json(f"{base}/api/v1/sessions/{session_id}", timeout)
    sources_resp = fetch_json(f"{base}/api/v1/sessions/{session_id}/sources", timeout)
    claims_resp = fetch_json(f"{base}/api/v1/sessions/{session_id}/claims", timeout)

    claim_details: list[dict[str, Any]] = []
    for claim in claims_resp.get("claims", []):
        claim_id = claim.get("id")
        if not claim_id:
            continue
        detail = fetch_json(f"{base}/api/v1/claims/{claim_id}", timeout)
        claim_details.append(detail)

    try:
        report = fetch_json(f"{base}/api/v1/sessions/{session_id}/report", timeout)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            report = None
        else:
            raise

    return {
        "runner": "veritas_api",
        "session_id": session_id,
        "research_question": session.get("research_question"),
        "session_status": session.get("status"),
        "sources": sources_resp.get("sources", []),
        "search_runs": sources_resp.get("search_runs", []),
        "gap_search_summary": sources_resp.get("gap_search_summary"),
        "claims": claim_details,
        "report": report,
        "model_name": report.get("model_name") if isinstance(report, dict) else None,
        "prompt_version": report.get("prompt_version") if isinstance(report, dict) else None,
        "recorded_at": utc_now_iso(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Export completed Veritas sessions for evaluation.")
    parser.add_argument("--api-base-url", type=str, default="http://localhost:8000")
    parser.add_argument("--dataset-version", type=str, default="1.0.0")
    parser.add_argument("--pipeline-version", type=str, default=None)
    parser.add_argument("--session-ids", nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    for session_id in args.session_ids:
        snapshot = collect_session_snapshot(args.api_base_url, session_id, args.timeout)
        snapshot["dataset_version"] = args.dataset_version
        snapshot["pipeline_version"] = args.pipeline_version
        rows.append(snapshot)

    with args.out.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"Wrote {len(rows)} Veritas snapshots to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
