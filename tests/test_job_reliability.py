import pytest
from fastapi.testclient import TestClient

from app.assessment import jobs, queries
from app.main import app
from app.storage.database import transaction
from app.storage.evaluations import initialize_store


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.delenv("COGNIS_DATABASE_URL", raising=False)
    monkeypatch.setenv("COGNIS_DATABASE_PATH", str(tmp_path / "assurance.db"))
    initialize_store()


def test_restart_recovers_without_duplicate_checks(isolated):
    j = jobs.create("a", "baseline", ["approval", "schema"])["id"]
    jobs.transition("a", j, "approve")
    old = jobs.claim()
    jobs.advance(*old)
    with transaction(write=True) as db:
        db.execute("UPDATE assessment_jobs SET expires=0 WHERE id=?", (j,))
    new = jobs.claim()
    assert not jobs.advance(*old)
    while jobs.advance(*new):
        pass
    assert len(jobs.detail("a", j)["checks"]) == 2
    assert [r["detail"] for r in jobs.events("a", j, 0)].count("approval fail") == 1


def test_aggregate_includes_more_than_100(isolated):
    with transaction(write=True) as db:
        for i in range(125):
            db.execute(
                """INSERT INTO assessment_jobs(id,tenant,target,suite,plan,state,created,updated,ended)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    str(i),
                    "t",
                    "improved",
                    "agent-policy-v1",
                    "[]",
                    "completed",
                    "2026",
                    "2026",
                    "2026",
                ),
            )
    assert queries.metrics("t")["total"] == 125
    assert queries.metrics("other")["total"] == 0


def test_api_limits_and_unknown_target(isolated):
    with TestClient(app) as client:
        assert client.post("/api/v1/assessments", content=b"x" * 66000).status_code == 413
        assert (
            client.post("/api/v1/assessments", content="[" * 20 + "0" + "]" * 20).status_code == 422
        )
        assert (
            client.post(
                "/api/v1/assessments",
                json={"target": "external", "endpoint": "https://example.invalid"},
            ).status_code
            == 422
        )


def test_delete_is_tenant_scoped_and_removes_evidence(isolated):
    j = jobs.create("owner", "baseline", ["approval"])["id"]
    jobs.transition("owner", j, "approve")
    task = jobs.claim()
    while jobs.advance(*task):
        pass
    with pytest.raises(jobs.JobError):
        jobs.delete("other", j)
    jobs.delete("owner", j)
    with transaction() as db:
        assert not db.execute("SELECT * FROM assessment_checks WHERE job=?", (j,)).fetchall()
        assert not db.execute("SELECT * FROM assessment_events WHERE job=?", (j,)).fetchall()


def test_parallel_claims_stay_unique_and_respect_each_tenant(isolated, monkeypatch):
    from collections import Counter
    from concurrent.futures import ThreadPoolExecutor

    monkeypatch.setattr(jobs, "MAX_PENDING_PER_TENANT", 3)
    monkeypatch.setattr(jobs, "MAX_PENDING", 5)
    for tenant in ["a", "a", "a", "b", "b"]:
        job = jobs.create(tenant, "baseline", ["schema"])
        jobs.transition(tenant, job["id"], "approve")
    for tenant, expected in (("a", 429), ("c", 503)):
        with pytest.raises(jobs.JobError) as exc:
            jobs.create(tenant, "baseline")
        assert exc.value.status == expected
    with ThreadPoolExecutor(5) as pool:
        tasks = [t for t in pool.map(lambda _: jobs.claim(), range(5)) if t]
    assert len({t[1] for t in tasks}) == 4
    assert Counter(t[0] for t in tasks) == {"a": 2, "b": 2}
    for task in tasks:
        while jobs.advance(*task):
            pass
    assert jobs.claim()[0] == "a"


def test_expired_deadline_stops_before_next_check(isolated):
    job = jobs.create("a", "improved", ["schema"])["id"]
    jobs.transition("a", job, "approve")
    task = jobs.claim()
    with transaction(write=True) as db:
        db.execute("UPDATE assessment_jobs SET deadline=0 WHERE id=?", (job,))
    assert not jobs.advance(*task)
    assert jobs.detail("a", job)["state"] == "failed"
    assert not jobs.detail("a", job)["checks"]


def test_resume_event_stream_and_polling_have_same_tenant_boundary(isolated, monkeypatch):
    monkeypatch.setenv("COGNIS_API_KEYS_JSON", '{"test-local-a":"a","test-local-b":"b"}')
    job = jobs.create("a", "improved", ["schema"])["id"]
    jobs.transition("a", job, "approve")
    task = jobs.claim()
    while jobs.advance(*task):
        pass
    url = f"/api/v1/assessments/{job}"
    with TestClient(app) as client:
        headers = {"Authorization": "Bearer test-local-a", "Last-Event-ID": "4"}
        stream = client.get(url + "/stream?after=2", headers=headers)
        assert stream.headers["content-type"].startswith("text/event-stream")
        ids = [int(v[4:]) for v in stream.text.splitlines() if v.startswith("id: ")]
        rows = client.get(url + "/events?after=4", headers=headers).json()
        assert ids == [r["seq"] for r in rows]
        assert ids[0] == 5 and rows[-1]["detail"] == "completed"
        for path in ["/stream", "/events", "/report", ""]:
            other = {"Authorization": "Bearer test-local-b"}
            assert client.get(url + path, headers=other).status_code == 404
            assert client.get(url + path).status_code == 401


def test_time_filter_trend_limit_and_completed_paging(isolated):
    import json
    from datetime import UTC, datetime, timedelta

    start = datetime(2026, 1, 1, tzinfo=UTC)
    summary = json.dumps(
        {"score": 100, "coverage": 1, "critical": 0, "confidence": "complete fixture coverage"}
    )
    with transaction(write=True) as db:
        for index in range(125):
            stamp = start + timedelta(minutes=index)
            duration = 27 if index == 0 else 2
            db.execute(
                """INSERT INTO assessment_jobs
                (id,tenant,target,suite,plan,state,created,updated,started,ended,summary)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    str(index),
                    "t",
                    "improved",
                    "agent-policy-v1",
                    "[]",
                    "completed",
                    stamp.isoformat(),
                    stamp.isoformat(),
                    stamp.isoformat(),
                    (stamp + timedelta(seconds=duration)).isoformat(),
                    summary,
                ),
            )
    later = jobs.create("t", "baseline")["id"]
    jobs.transition("t", later, "cancel")
    result = queries.metrics("t")
    assert result["total"] == 126 and len(result["recent"]) == 6
    assert result["average_seconds"] == pytest.approx(2.2, abs=0.001)
    assert len(result["trend"]) == 100 and result["trend"][0]["id"] == "25"
    assert result["latest"]["id"] == "124"
    filtered = queries.metrics(
        "t", target="improved", since=(start + timedelta(minutes=120)).isoformat()
    )
    assert filtered["total"] == len(filtered["trend"]) == 5
    assert len(jobs.list_jobs("t", 50, 100, completed=True)["items"]) == 25
    assert jobs.list_jobs("t", finished=True)["total"] == 126
