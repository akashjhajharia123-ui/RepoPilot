"""Deterministic end-to-end test: ingest a fixture repo with a seeded bug,
index it, submit the issue, retrieve context, apply the known-good fixture
patch, run real pytest via LocalSubprocessRunner inside a disposable
workspace, and confirm evidence-backed success. This mirrors what
scripts/run_evals.py does for all six fixtures, but as a pytest-native
assertion for CI.
"""
import json
from pathlib import Path

from app.agents.fixture_provider import FixturePatchProvider
from app.models import Issue
from app.sandbox.runner import LocalSubprocessRunner
from app.services.agent_run_service import AgentRunOrchestrator
from app.services.indexing_service import index_snapshot
from app.services.ingestion_service import ingest_local_repository

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TASK_DIR = REPO_ROOT / "evals" / "tasks" / "05_failing_unit_test"


def test_seeded_average_zero_division_bug_resolved_end_to_end(db):
    task = json.loads((TASK_DIR / "task.json").read_text())
    expected_diff = (TASK_DIR / "expected_patch.diff").read_text()

    _repo, snapshot = ingest_local_repository(db, path=str(TASK_DIR / "repo"), display_name=task["id"])
    snapshot = index_snapshot(db, snapshot)
    assert snapshot.status == "indexed"
    assert snapshot.file_count >= 2

    issue = Issue(snapshot_id=snapshot.id, title=task["title"], description=task["description"])
    db.add(issue)
    db.commit()

    provider = FixturePatchProvider(expected_diff, task["expected_files"])
    orchestrator = AgentRunOrchestrator(db, llm_provider=provider, sandbox_runner=LocalSubprocessRunner())
    run = orchestrator.run(issue)

    assert run.status == "SUCCEEDED"
    result = run.result_json
    assert result["diff"] == expected_diff
    assert any(e["path"] == "statsutil.py" for e in result["evidence"])
    assert result["confidence"]["label"] == "HIGH"

    from app.models import PatchCandidate, ValidationRun

    candidate = db.query(PatchCandidate).filter(PatchCandidate.run_id == run.id).one()
    validations = db.query(ValidationRun).filter(ValidationRun.patch_candidate_id == candidate.id).all()
    assert any(v.status == "passed" and "pytest" in v.command for v in validations)
