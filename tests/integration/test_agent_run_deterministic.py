"""Deterministic integration test of the full agent run pipeline using the
FixturePatchProvider and FakeRunner, without any real subprocess execution."""
from app.agents.fixture_provider import FixturePatchProvider
from app.models import Issue
from app.sandbox.runner import CommandResult, FakeRunner
from app.services.agent_run_service import AgentRunOrchestrator
from app.services.indexing_service import index_snapshot
from app.services.ingestion_service import ingest_local_repository

DIFF = """--- a/main.py
+++ b/main.py
@@ -1,2 +1,2 @@
 def add(a, b):
-    return a + b
+    return a + b  # reviewed
"""


def test_agent_run_succeeds_with_fake_runner_when_tests_pass(db, tmp_repo):
    (tmp_repo / "pyproject.toml").write_text("[project]\nname='x'\nversion='0.1'\n")
    _repo, snapshot = ingest_local_repository(db, path=str(tmp_repo), display_name="demo")
    index_snapshot(db, snapshot)

    issue = Issue(snapshot_id=snapshot.id, title="add() should be reviewed", description="cosmetic change")
    db.add(issue)
    db.commit()

    runner = FakeRunner({"python -m pytest -q": CommandResult("python -m pytest -q", 0, False, 5, "2 passed", "")})
    provider = FixturePatchProvider(DIFF, ["main.py"])
    orchestrator = AgentRunOrchestrator(db, llm_provider=provider, sandbox_runner=runner)

    run = orchestrator.run(issue)

    assert run.status == "SUCCEEDED"
    assert run.result_json["diff"] == DIFF
    assert run.result_json["confidence"]["label"] in {"MEDIUM", "HIGH"}


def test_agent_run_fails_honestly_when_tests_fail(db, tmp_repo):
    (tmp_repo / "pyproject.toml").write_text("[project]\nname='x'\nversion='0.1'\n")
    _repo, snapshot = ingest_local_repository(db, path=str(tmp_repo), display_name="demo")
    index_snapshot(db, snapshot)

    issue = Issue(snapshot_id=snapshot.id, title="break something", description="n/a")
    db.add(issue)
    db.commit()

    runner = FakeRunner(
        {"python -m pytest -q": CommandResult("python -m pytest -q", 1, False, 5, "", "1 failed")}
    )
    provider = FixturePatchProvider(DIFF, ["main.py"])
    orchestrator = AgentRunOrchestrator(db, llm_provider=provider, sandbox_runner=runner)

    run = orchestrator.run(issue)

    assert run.status in {"FAILED", "NEEDS_REVIEW"}
    assert run.result_json["status"] != "SUCCEEDED"
    # Never claim success without passing validation evidence:
    assert run.iteration_count == 3  # bounded revision loop exhausted (MAX_AGENT_ITERATIONS default)
