"""Isolated review archive and request-boundary regressions."""

import json

import pytest
from fastapi.testclient import TestClient

from app.assessment import jobs
from app.assessment.saved import QUICK
from app.main import app
from app.storage.database import transaction
from app.storage.evaluations import initialize_store

PATH = "/api/v1/reviews"


def sample():
    return {
        "kind": "recording",
        "current": {
            "runs": 1,
            "calls": 3,
            "controls": {
                name: {"observed": 3 if name == "ASI02" else 0, "flagged": 0} for name in QUICK
            },
        },
    }


def test_review_archive_restart_tenant_visibility_and_removal(monkeypatch):
    monkeypatch.setenv("COGNIS_API_KEYS_JSON", json.dumps({"red": "a", "blue": "b"}))
    a = {"Authorization": "Bearer red"}
    b = {"Authorization": "Bearer blue"}
    with TestClient(app) as client:
        assert client.get(PATH).status_code == 401
        assert client.post(PATH, json=sample()).status_code == 401
        resp = client.post(PATH, json=sample(), headers=a)
        assert resp.status_code == 201
        path = f"{PATH}/{resp.json()['id']}"
        assert client.get("/api/v1/metrics", headers=a).json()["total"] == 0
        assert client.get(PATH, headers=b).json()["total"] == 0
        assert client.delete(path, headers=b).status_code == 404
    with TestClient(app) as client:
        saved = client.get(PATH, headers=a).json()
        assert saved["total"] == 1 and saved["backend"] == "SQLite"
        assert saved["items"][0]["source"] == "unverified_review"
        assert saved["items"][0]["report"]["current"]["calls"] == 3
        assert client.delete(path, headers=a).status_code == 204
        assert client.get(PATH, headers=a).json()["total"] == 0


@pytest.mark.parametrize("bad", ["{}", '{"x":"t","x":"u"}', '{" ":"x"}'])
def test_invalid_tenant_map_never_opens_demo(monkeypatch, bad):
    monkeypatch.setenv("COGNIS_API_KEYS_JSON", bad)
    with TestClient(app) as client:
        assert client.get(PATH).status_code == 503


def test_no_free_text_in_saved_reviews(caplog):
    marker = "PRIVATE_FIXTURE"
    with TestClient(app) as client:
        bad_name = sample()
        bad_name["current"]["controls"][marker] = {"observed": 0, "flagged": 0}
        bad_counts = sample()
        bad_counts["current"]["controls"]["ASI03"]["flagged"] = 1
        for payload in (
            bad_name,
            bad_counts,
            {**sample(), "draft": marker},
            {**sample(), "current": {**sample()["current"], "runs": True}},
        ):
            resp = client.post(PATH, json=payload)
            assert resp.status_code == 422 and marker not in resp.text
        assert marker not in caplog.text
        assert client.get(PATH).json()["total"] == 0


def test_readiness_requires_review_storage():
    with TestClient(app) as client:
        with transaction(write=True) as db:
            db.execute("ALTER TABLE saved_reviews RENAME TO unavailable_reviews")
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 503
        response = client.get(PATH)
        assert response.status_code == 503 and "saved_reviews" not in response.text
        with transaction(write=True) as db:
            db.execute("ALTER TABLE unavailable_reviews RENAME TO saved_reviews")
        assert client.get("/health/ready").status_code == 200


def test_retention_and_migration_replay():
    with TestClient(app) as client:
        for _ in range(2):
            assert client.post(PATH, json=sample()).status_code == 201
        initialize_store()
        page = client.get(PATH + "?limit=1").json()
        assert len(page["items"]) == 1 and page["total"] == 2
        key = page["items"][0]["id"]
        with transaction(write=True) as db:
            db.execute("UPDATE saved_reviews SET created=? WHERE id=?", ("2000-01-01", key))
        assert jobs.expire(0) == 0
        assert jobs.expire(1) == 1
        assert client.get(PATH).json()["total"] == 1
