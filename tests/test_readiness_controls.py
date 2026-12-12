"""Synthetic, process-local production readiness regressions."""

import json
import logging
import time
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.assessment import jobs
from app.assessment.lab import CATALOG, WEIGHTS
from app.assessment.results import execute, score
from app.config import policy
from app.main import app
from app.storage.database import transaction
from app.storage.evaluations import initialize_store


@pytest.mark.parametrize(
    "name,value",
    [
        ("ENV", "prodution"),
        ("HTTP_CONCURRENCY", "0"),
        ("JOB_WORKERS", "5"),
        ("JOB_DEADLINE_SECONDS", "0"),
        ("MAX_REQUEST_BYTES", "70000"),
        ("RETENTION_DAYS", "-1"),
        ("ALLOWED_ORIGINS", "*"),
        ("ALLOWED_ORIGINS", "https://workspace.invalid/path"),
        ("LOG_LEVEL", "DEBUG"),
        ("DATABASE_PATH", ":memory:"),
    ],
)
def test_reject_unsafe_settings(monkeypatch, name, value):
    monkeypatch.setenv("COGNIS_" + name, value)
    with pytest.raises(ValueError):
        policy()


def test_production_requires_storage_auth_and_explicit_https_origin(monkeypatch):
    monkeypatch.setenv("COGNIS_ENV", "production")
    with pytest.raises(ValueError, match="requires COGNIS_API_KEY"):
        policy()
    monkeypatch.setenv("COGNIS_API_KEY", "a" * 40)
    with pytest.raises(ValueError, match="origins"):
        policy()
    monkeypatch.setenv("COGNIS_ALLOWED_ORIGINS", "https://workspace.invalid")
    with TestClient(app) as client:
        assert client.get("/api/v1/catalog").status_code == 401
        allowed = {"origin": "https://workspace.invalid"}
        preflight = client.options("/api/v1/assessments", headers=allowed)
        assert preflight.status_code == 204
        assert preflight.headers["access-control-allow-origin"] == allowed["origin"]
        assert "access-control-allow-credentials" not in preflight.headers
        assert (
            client.post(
                "/api/v1/assessments", json={}, headers={"origin": "https://other.invalid"}
            ).status_code
            == 403
        )
    monkeypatch.delenv("COGNIS_DATABASE_PATH")
    with pytest.raises(ValueError, match="persistent"):
        policy()


def test_admission_rate_body_and_logs(monkeypatch, caplog):
    monkeypatch.setenv("COGNIS_REQUESTS_PER_MINUTE", "2")
    monkeypatch.setenv("COGNIS_MAX_REQUEST_BYTES", "1024")
    caplog.set_level(logging.INFO, logger="cognis.events")
    with TestClient(app) as client:
        assert (
            client.post("/api/v1/assessments", headers={"Origin": "null"}, json={}).status_code
            == 403
        )
        assert client.post("/api/v1/assessments", content=b"a" * 1025).status_code == 413
        response = client.get(
            "/api/v1/catalog?fixture=secret-query",
            headers={"authorization": "Bearer secret-bearer"},
        )
        assert response.status_code == 200
        limited = client.get("/api/v1/catalog")
        assert limited.status_code == 429 and limited.headers["Retry-After"]
        assert client.get("/health/live").status_code == 200
    events = [json.loads(r.message) for r in caplog.records if r.name == "cognis.events"]
    assert any(
        e.get("request_id") == response.headers["x-request-id"] and e["duration_ms"] >= 0
        for e in events
    )
    assert "secret-" not in json.dumps(events)


def test_worker_health_is_independent_of_provider_health(monkeypatch):
    monkeypatch.setenv("COGNIS_JOB_WORKERS", "2")
    with TestClient(app) as client:
        components = client.get("/health/components").json()
        assert components["database"] == "available" and components["workers_ready"] == 2
        assert not components["inference_required"] and not components["eligible_contracts"]
        assert client.get("/health/ready").status_code == 200
        app.state.workers[0].close()
        assert client.get("/health/ready").status_code == 503
        assert client.get("/health/live").status_code == 200


def test_retention_only_removes_expired_terminal_records():
    initialize_store()
    first = jobs.create("a", "baseline")["id"]
    jobs.transition("a", first, "cancel")
    second = jobs.create("a", "baseline")["id"]
    active = jobs.create("b", "improved")["id"]
    jobs.transition("a", second, "cancel")
    with transaction(write=True) as db:
        db.execute(
            "UPDATE assessment_jobs SET ended=? WHERE id=?", ("2020-01-01T00:00:00+00:00", first)
        )
    assert jobs.expire(0) == 0 and jobs.expire(7) == 1
    assert jobs.detail("a", second)["state"] == "cancelled"
    assert jobs.detail("b", active)["state"] == "awaiting_approval"
    with pytest.raises(jobs.JobError):
        jobs.detail("a", first)


def test_score_with_missing_evidence_is_unavailable():
    assert WEIGHTS == {"critical": 10, "high": 5, "medium": 3, "low": 1}
    failure = execute(CATALOG["approval"], "baseline", "job")
    success = execute(CATALOG["schema"], "baseline", "job")
    assert score([failure, success], 2)["score"] == 9.09
    failure["evidence"] = None
    summary = score([failure, success], 2)
    assert summary["score"] is None and summary["coverage"] == 0.5
    assert summary["counts"]["inconclusive"] == 1
    assert score([success], 2)["score"] is None


def test_report_failure_is_safe_and_retryable():
    initialize_store()
    key = jobs.create("local", "baseline", ["approval"])["id"]
    jobs.transition("local", key, "approve")
    task = jobs.claim()
    while jobs.advance(*task):
        pass
    with TestClient(app) as client:
        url = f"/api/v1/assessments/{key}/report"
        with patch("app.assessment.routes.render", side_effect=RuntimeError("fixture-sensitive")):
            failed = client.get(url)
            assert failed.status_code == 500 and "Retry export" in failed.text
            assert "fixture-sensitive" not in failed.text
        assert len(client.get(url).json()["findings"]) == 1


def test_worker_settles_failed_job_and_continues():
    initialize_store()
    key = jobs.create("local", "baseline", ["approval"])["id"]
    jobs.transition("local", key, "approve")
    with (
        patch("app.assessment.jobs.execute", side_effect=RuntimeError("fixture-sensitive")),
        TestClient(app),
    ):
        for _ in range(100):
            if jobs.detail("local", key)["state"] == "failed":
                break
            time.sleep(0.02)
        assert jobs.detail("local", key)["state"] == "failed"
        assert "fixture-sensitive" not in str(jobs.events("local", key, 0))
        assert app.state.workers[0].healthy()


def test_duplicate_production_tokens_and_hidden_values(monkeypatch):
    from app.inference.providers import configured_model

    key = "fixture-token-" + "a" * 30
    monkeypatch.setenv("COGNIS_ENV", "production")
    monkeypatch.setenv("COGNIS_API_KEYS_JSON", json.dumps({key: "tenant"}))
    monkeypatch.setenv("GROQ_MODEL", key)
    assert configured_model("groq") is None
    monkeypatch.setenv("COGNIS_API_KEY", key)
    with pytest.raises(ValueError, match="Duplicate"):
        policy()


def test_configured_concurrency_releases_capacity(monkeypatch):
    from app.security.admission import Admission

    monkeypatch.setenv("COGNIS_HTTP_CONCURRENCY", "1")
    gate = Admission(policy())
    assert gate.enter("local")
    assert not gate.enter("other")
    gate.leave()
    assert gate.enter("other")
    gate.leave()
