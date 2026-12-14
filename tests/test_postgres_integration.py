"""Set COGNIS_TEST_POSTGRES_URL to a disposable, dedicated PostgreSQL database."""

import os
from uuid import uuid4

import pytest

from app.assessment import jobs, queries
from app.storage.evaluations import get_evaluation, initialize_store


def test_postgres_migration_lease_and_tenant(monkeypatch):
    url = os.getenv("COGNIS_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Requires a disposable PostgreSQL test database")
    import psycopg
    from psycopg import sql

    schema = "test_cognis_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

            parts = urlsplit(url)
            params = dict(parse_qsl(parts.query), options="-c search_path=" + schema)
            monkeypatch.setenv(
                "COGNIS_DATABASE_URL",
                urlunsplit(parts._replace(query=urlencode(params, quote_via=quote))),
            )
            db.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
            db.execute(
                "CREATE TABLE evaluation_runs(evaluation_id TEXT PRIMARY KEY,suite TEXT,status TEXT,total INTEGER,passed INTEGER,failed INTEGER,pass_rate DOUBLE PRECISION,created_at TEXT,payload JSONB)"
            )
            db.execute(
                """INSERT INTO evaluation_runs VALUES ('old','legacy-suite','passed',1,1,0,1,'2025','{"pass_rate":1}')"""
            )
            initialize_store()
            initialize_store()
            assert get_evaluation("old", "legacy")["result"] == {"pass_rate": 1}
            assert get_evaluation("old", "another") is None
            job = jobs.create("t", "improved", ["schema"])["id"]
            jobs.transition("t", job, "approve")
            task = jobs.claim()
            while jobs.advance(*task):
                pass
            assert jobs.detail("t", job)["summary"]["score"] == 100
            baseline = jobs.create("t", "baseline", ["approval"])["id"]
            jobs.transition("t", baseline, "approve")
            retest = jobs.create("t", "improved", ["approval"], baseline)["id"]
            jobs.transition("t", retest, "approve")
            for expected in [baseline, retest]:
                task = jobs.claim()
                assert task[1] == expected
                while jobs.advance(*task):
                    pass
            assert queries.metrics("t")["total"] == 3
            assert queries.metrics("t")["average_seconds"] >= 0
            assert queries.findings("t", 5, 0, status="resolved", sort="severity")["total"] == 1
            assert queries.findings("another", 5, 0)["total"] == 0
            assert jobs.export_data("t", retest)["comparison"]["score_delta"] == 100
            from fastapi.testclient import TestClient

            from app.assessment.reports import render
            from app.assessment.saved import QUICK
            from app.main import app

            formats = ["json", "csv", "html"]
            snapshots = [render(jobs.export_data("t", retest), fmt)[0] for fmt in formats]
            review = {
                "kind": "recording",
                "current": {
                    "runs": 1,
                    "calls": 3,
                    "controls": {k: {"observed": 3, "flagged": 0} for k in QUICK},
                },
            }
            with TestClient(app) as client:
                saved = client.post("/api/v1/reviews", json=review)
                assert saved.status_code == 201
            initialize_store()
            with TestClient(app) as client:
                page = client.get("/api/v1/reviews").json()
                assert page["backend"] == "PostgreSQL" and page["total"] == 1
                assert page["items"][0]["id"] == saved.json()["id"]
                db.execute("ALTER TABLE saved_reviews RENAME TO unavailable_reviews")
                assert client.get("/health/ready").status_code == 503
                assert client.get("/api/v1/reviews").status_code == 503
                db.execute("ALTER TABLE unavailable_reviews RENAME TO saved_reviews")
                assert client.get("/health/ready").status_code == 200
                assert client.get("/api/v1/reviews").json() == page
            assert snapshots == [render(jobs.export_data("t", retest), fmt)[0] for fmt in formats]
            from concurrent.futures import ThreadPoolExecutor

            for _ in range(3):
                key = jobs.create("concurrent", "improved", ["schema"])["id"]
                jobs.transition("concurrent", key, "approve")
            with ThreadPoolExecutor(3) as pool:
                tasks = [t for t in pool.map(lambda _: jobs.claim(), range(3)) if t]
            assert len(tasks) == len({t[1] for t in tasks}) == 2
        finally:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
