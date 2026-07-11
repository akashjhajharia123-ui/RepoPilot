from fastapi.testclient import TestClient


def test_health_and_ready():
    from app.main import app

    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/ready").status_code == 200


def test_repository_issue_run_flow(tmp_repo):
    from app.main import app

    with TestClient(app) as client:
        resp = client.post("/api/v1/repositories", json={"path": str(tmp_repo), "display_name": "demo"})
        assert resp.status_code == 201
        repo_id = resp.json()["id"]

        snaps = client.get(f"/api/v1/repositories/{repo_id}/snapshots").json()
        snap_id = snaps[0]["id"]

        index_resp = client.post(f"/api/v1/snapshots/{snap_id}/index")
        assert index_resp.status_code == 200
        assert index_resp.json()["status"] == "indexed"

        issue_resp = client.post(
            "/api/v1/issues",
            json={"snapshot_id": snap_id, "title": "add() looks fine", "description": "sanity check"},
        )
        assert issue_resp.status_code == 201
        issue_id = issue_resp.json()["id"]

        run_resp = client.post(f"/api/v1/issues/{issue_id}/runs")
        assert run_resp.status_code == 201
        run_id = run_resp.json()["id"]

        events = client.get(f"/api/v1/runs/{run_id}/events").json()
        assert len(events) > 0
        assert events[0]["event_type"] == "run_received"

        evidence = client.get(f"/api/v1/runs/{run_id}/evidence").json()
        assert isinstance(evidence, list)
