import sqlite3
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.storage.evaluations import get_evaluation, initialize_store


def test_storage_failure_keeps_503(tmp_path, monkeypatch):
    monkeypatch.setenv("COGNIS_DATABASE_PATH", str(tmp_path / "outage.db"))
    with TestClient(app) as client, patch("app.main.save_evaluation", side_effect=RuntimeError):
        assert client.post("/evaluations", json={}).status_code == 503


def test_pre_tenant_history_survives_repeated_migration(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    monkeypatch.setenv("COGNIS_DATABASE_PATH", str(path))
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE evaluation_runs(evaluation_id TEXT PRIMARY KEY, suite TEXT, status TEXT, total INTEGER, passed INTEGER, failed INTEGER, pass_rate REAL, created_at TEXT, payload TEXT)"
        )
        db.execute(
            """INSERT INTO evaluation_runs VALUES ('one','old','passed',1,1,0,1,'2025','{"pass_rate":1}')"""
        )
    initialize_store()
    initialize_store()
    assert get_evaluation("one", "legacy")["result"] == {"pass_rate": 1}
    assert get_evaluation("one", "local") is None


def test_assessment_database_outage_is_sanitized(monkeypatch, caplog):
    from app.storage import database

    def unavailable():
        raise sqlite3.OperationalError("private storage failure fixture-credential")

    with TestClient(app) as client:
        monkeypatch.setattr(database, "_connect", unavailable)
        for response in (
            client.get("/api/v1/metrics"),
            client.post("/api/v1/assessments", json={}),
        ):
            assert response.status_code == 503
            assert response.json() == {"detail": "Persistence backend unavailable"}
        assert client.get("/health/live").status_code == 200
    assert "fixture-credential" not in caplog.text


def test_request_validation_and_settings_hide_misplaced_credentials(monkeypatch):
    marker = "fixture-credential-value"
    monkeypatch.setenv("GROQ_API_KEY", marker)
    monkeypatch.setenv("COHERE_MODEL", marker)
    with TestClient(app) as client:
        registry = client.get("/api/v1/modelmesh")
        assert registry.status_code == 200 and marker not in registry.text
        bad = client.post("/api/v1/assessments", json={"target": marker})
        assert bad.status_code == 422 and marker not in bad.text
