#!/usr/bin/env python3
"""Runs the deterministic evaluation harness end to end.

Uses a dedicated SQLite database and storage root under evals/reports/.run_state
so it never touches development/production data. Uses the FixturePatchProvider
(an evaluation-only oracle, see app/agents/fixture_provider.py) and the
LocalSubprocessRunner sandbox, which is acceptable here because every fixture
repository is authored by RepoPilot's own test suite and fully trusted — this
is NOT the code path used for arbitrary/untrusted user repositories.

Usage:
    python scripts/run_evals.py
"""
from __future__ import annotations

import csv
import json
import os
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

EVAL_STATE_DIR = REPO_ROOT / "evals" / "reports" / ".run_state"
shutil.rmtree(EVAL_STATE_DIR, ignore_errors=True)
EVAL_STATE_DIR.mkdir(parents=True, exist_ok=True)

os.environ["DATABASE_URL"] = f"sqlite:///{EVAL_STATE_DIR / 'evals.db'}"
os.environ["STORAGE_ROOT"] = str(EVAL_STATE_DIR / "storage")
os.environ["LLM_PROVIDER"] = "fake"
os.environ["SANDBOX_BACKEND"] = "local_unsafe"

from app.agents.fixture_provider import FixturePatchProvider  # noqa: E402
from app.db.base import SessionLocal, init_db  # noqa: E402
from app.evaluation.metrics import TaskResult, aggregate  # noqa: E402
from app.models import Issue  # noqa: E402
from app.sandbox.runner import LocalSubprocessRunner  # noqa: E402
from app.services.agent_run_service import AgentRunOrchestrator  # noqa: E402
from app.services.indexing_service import index_snapshot  # noqa: E402
from app.services.ingestion_service import ingest_local_repository  # noqa: E402

TASKS_DIR = REPO_ROOT / "evals" / "tasks"
REPORTS_DIR = REPO_ROOT / "evals" / "reports"


def run_task(task_dir: Path) -> TaskResult:
    task = json.loads((task_dir / "task.json").read_text())
    expected_diff = (task_dir / "expected_patch.diff").read_text()
    db = SessionLocal()
    try:
        _repo, snapshot = ingest_local_repository(
            db, path=str(task_dir / "repo"), display_name=task["id"]
        )
        index_snapshot(db, snapshot)

        issue = Issue(
            snapshot_id=snapshot.id, title=task["title"], description=task["description"]
        )
        db.add(issue)
        db.commit()

        provider = FixturePatchProvider(expected_diff, task["expected_files"])
        orchestrator = AgentRunOrchestrator(
            db, llm_provider=provider, sandbox_runner=LocalSubprocessRunner()
        )
        run = orchestrator.run(issue)
        result_json = run.result_json or {}
        evidence_paths = [e["path"] for e in result_json.get("evidence", [])]

        validation_passed = result_json.get("status") == "SUCCEEDED"
        patch_applied = bool(result_json.get("diff"))

        return TaskResult(
            task_id=task["id"],
            retrieved_paths=evidence_paths,
            expected_files=task["expected_files"],
            patch_applied=patch_applied,
            validation_passed=validation_passed,
            end_to_end_status=result_json.get("status", "UNKNOWN"),
            iterations=run.iteration_count or 1,
            confidence_label=result_json.get("confidence", {}).get("label", "UNKNOWN"),
        )
    except Exception as exc:  # noqa: BLE001
        return TaskResult(
            task_id=task["id"],
            retrieved_paths=[],
            expected_files=task.get("expected_files", []),
            patch_applied=False,
            validation_passed=False,
            end_to_end_status="ERROR",
            iterations=0,
            confidence_label="LOW",
            error=str(exc),
        )
    finally:
        db.close()


def main() -> int:
    init_db()
    task_dirs = sorted(p for p in TASKS_DIR.iterdir() if p.is_dir())
    results = [run_task(d) for d in task_dirs]
    metrics = aggregate(results)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).isoformat()

    json_path = REPORTS_DIR / "eval_report.json"
    json_path.write_text(json.dumps({"generated_at": timestamp, **metrics.__dict__}, indent=2))

    csv_path = REPORTS_DIR / "eval_report.csv"
    with csv_path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(metrics.per_task[0].keys()) if metrics.per_task else [])
        writer.writeheader()
        for row in metrics.per_task:
            writer.writerow(row)

    md_path = REPORTS_DIR / "eval_report.md"
    lines = [
        "# RepoPilot Evaluation Report",
        f"Generated: {timestamp}",
        "",
        "## Aggregate metrics",
        "",
        f"- Task count: {metrics.task_count}",
        f"- Retrieval hit@k: {metrics.retrieval_hit_at_k:.2f}",
        f"- Relevant-file recall: {metrics.relevant_file_recall:.2f}",
        f"- Patch apply rate: {metrics.patch_apply_rate:.2f}",
        f"- Validation pass rate: {metrics.validation_pass_rate:.2f}",
        f"- End-to-end resolution rate: {metrics.end_to_end_resolution_rate:.2f}",
        f"- Average iterations: {metrics.average_iterations:.2f}",
        f"- False success rate: {metrics.false_success_rate:.2f}",
        "",
        "## Per-task results",
        "",
        "| Task | Retrieval hit | Recall | Patch applied | Validation passed | Status | Iterations | Confidence |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in metrics.per_task:
        lines.append(
            f"| {row['task_id']} | {row['retrieval_hit']} | {row['relevant_file_recall']:.2f} | "
            f"{row['patch_applied']} | {row['validation_passed']} | {row['status']} | "
            f"{row['iterations']} | {row['confidence']} |"
        )
    md_path.write_text("\n".join(lines) + "\n")

    print(f"Wrote {json_path}\nWrote {csv_path}\nWrote {md_path}")
    print(json.dumps({k: v for k, v in metrics.__dict__.items() if k != "per_task"}, indent=2))
    return 0 if metrics.end_to_end_resolution_rate > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
