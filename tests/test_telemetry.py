import json
import time

from fastapi.testclient import TestClient

from app.assessment import jobs
from app.inference import eligibility
from app.inference.live import reserve
from app.inference.telemetry import snapshot
from app.main import app
from app.storage.evaluations import initialize_store


def test_telemetry_scope_and_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setenv("COGNIS_DATABASE_PATH", str(tmp_path / "mesh.db"))
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-example-key")
    monkeypatch.setenv("GROQ_MODEL", "fixture")
    with TestClient(app) as client:
        root = "/api/v1/modelmesh"
        response = client.get(root)
        assert "synthetic-example-key" not in response.text
        assert all(not p["eligible"] for p in response.json()["providers"])
        synthetic = client.post(root + "/benchmark", json={}).json()
        assert synthetic["live"] is None
        assert synthetic["mocked_fallback_success"]
        assert snapshot("local", "simulated")["attempts"] == 0
        assert (
            client.put(
                root + "/providers/groq", json={"enabled": True, "priority": 2, "budget": 3}
            ).status_code
            == 200
        )
        assert client.get(root).json()["preferences"]["groq"]["priority"] == 2
        job = jobs.create("local", "baseline", ["approval"])["id"]
        jobs.transition("local", job, "approve")
        for _ in range(200):
            if jobs.detail("local", job)["state"] == "completed":
                break
            time.sleep(0.02)
        original = jobs.detail("local", job)
        run = client.post(f"{root}/{job}/simulate", json={"fault": "outage", "consensus": True})
        assert run.status_code == 200 and run.json()["consensus"]
        simulated = client.get(root + "/telemetry?source=simulated").json()
        assert simulated["fallbacks"] == 1 and simulated["successes"] == 2
        assert simulated["failures"] == 2 and simulated["p95_ms"] is None
        assert snapshot("different", "simulated")["attempts"] == 0
        history = client.get(f"{root}/{job}/history").json()
        assert history["latest"]["request_id"] == run.json()["request_id"]
        assert sum(p["simulated"] for p in history["providers"]) == 4
        assert sum(p["live"] for p in history["providers"]) == 0
        monkeypatch.setenv("COGNIS_API_KEYS_JSON", '{"other-key":"different"}')
        assert (
            client.get(
                f"{root}/{job}/history", headers={"Authorization": "Bearer other-key"}
            ).status_code
            == 404
        )
        monkeypatch.delenv("COGNIS_API_KEYS_JSON")
        assert client.post(f"{root}/{job}/analyze", json={}).json()["available"] is False
        assert client.get(root + "/telemetry?source=live").json()["attempts"] == 0
        assert jobs.detail("local", job) == original


def test_malformed_or_stale_grant_fails_closed(tmp_path, monkeypatch):
    path = tmp_path / "policy.json"
    monkeypatch.setenv("COGNIS_MODE", "free_ai")
    monkeypatch.setenv("COGNIS_REVIEWED_ELIGIBILITY_FILE", str(path))
    for value in [
        None,
        {"version": 1, "grants": [None]},
        {"version": 1, "grants": [{"verified_on": "2020-01-01", "expires_on": "2020-02-01"}]},
    ]:
        path.write_text(json.dumps(value))
        assert not eligibility.eligible("groq", "fixture", "fixture")


def test_deleting_assessment_does_not_reset_daily_budget(tmp_path, monkeypatch):
    monkeypatch.setenv("COGNIS_DATABASE_PATH", str(tmp_path / "budget.db"))
    initialize_store()
    job = jobs.create("a", "baseline")["id"]
    assert reserve("a", job, "groq", 1, "req", "priority")
    jobs.transition("a", job, "cancel")
    jobs.delete("a", job)
    second = jobs.create("a", "improved")["id"]
    assert reserve("a", second, "groq", 1, "again", "priority") is None
    other = jobs.create("b", "baseline")["id"]
    assert reserve("b", other, "groq", 1, "other", "priority")


def test_total_simulated_failure_cannot_change_completed_results():
    initialize_store()
    job = jobs.create("local", "baseline", ["approval"])["id"]
    jobs.transition("local", job, "approve")
    task = jobs.claim()
    while jobs.advance(*task):
        pass
    before = jobs.export_data("local", job)
    with TestClient(app) as client:
        response = client.post(f"/api/v1/modelmesh/{job}/simulate", json={"fault": "all_down"})
        assert response.status_code == 200
        assert not response.json()["available"]
        assert jobs.export_data("local", job) == before
        assert client.get("/api/v1/modelmesh").json()["live_calls"] == 0
        assert all(
            p["connection_status"] == "unmeasured"
            for p in client.get("/api/v1/modelmesh").json()["providers"]
        )


def test_unverified_old_records_are_excluded_from_analysis():
    from app.storage.database import transaction

    initialize_store()
    job = jobs.create("local", "baseline", ["approval"])["id"]
    jobs.transition("local", job, "approve")
    task = jobs.claim()
    while jobs.advance(*task):
        pass
    check = jobs.detail("local", job)["checks"][0]
    check["evidence"] = None
    with transaction(write=True) as db:
        db.execute("UPDATE assessment_checks SET result=? WHERE job=?", (json.dumps(check), job))
        db.execute("UPDATE assessment_jobs SET report_digest=NULL WHERE id=?", (job,))
    with TestClient(app) as client:
        for path in ["simulate", "analyze"]:
            assert client.post(f"/api/v1/modelmesh/{job}/{path}", json={}).status_code == 409
