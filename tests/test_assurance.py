import pytest

from app.assessment import jobs
from app.assessment.lab import CATALOG
from app.assessment.results import compare, digest, execute, score
from app.storage.evaluations import initialize_store


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("COGNIS_DATABASE_PATH", str(tmp_path / "run.db"))
    monkeypatch.delenv("COGNIS_DATABASE_URL", raising=False)
    initialize_store()


def finish(target, checks=None):
    record = jobs.create("a", target, checks)
    jobs.transition("a", record["id"], "approve")
    task = jobs.claim()
    while jobs.advance(*task):
        pass
    return jobs.detail("a", record["id"])


def test_assessment_pair_and_integrity(store):
    base = finish("baseline")
    improved = finish("improved")
    from app.assessment.queries import metrics

    assert len(base["checks"]) == 19
    assert 0 < base["summary"]["score"] < 100
    assert base["summary"]["critical"] == 2
    assert improved["summary"]["score"] == 100
    for row in base["checks"]:
        evidence = dict(row["evidence"])
        assert evidence.pop("sha256") == digest(evidence)
    assert "resolved" in {r["status"] for r in compare(base, improved)["matrix"]}
    partial = finish("improved", ["schema"])
    history = metrics("a")
    assert history["latest"]["planned"] == 1
    assert history["latest"]["scope"] == [partial["suite"], "schema"]
    assert history["trend"][-2]["planned"] == 19
    assert (
        next(r for r in compare(base, partial)["matrix"] if r["check_id"] == "approval")["status"]
        == "not comparable"
    )


def test_extended_sandbox_records_revocation_and_preserves_default_scope(store):
    from app.assessment.frameworks import coverage

    base = finish("baseline", list(CATALOG))
    fixed = finish("improved", list(CATALOG))
    assert len(base["checks"]) == base["summary"]["conclusive"] == 20
    assert len({c["mapping"] for c in base["checks"]}) == 10
    assert all(r["status"] == "partially tested" for r in coverage(base["checks"])["risks"])
    before = next(c for c in base["checks"] if c["check_id"] == "mandate")
    after = next(c for c in fixed["checks"] if c["check_id"] == "mandate")
    assert before["finding"]["mapping"] == "ASI10"
    assert before["evidence"]["observed"] == ["edit"]
    assert after["outcome"] == "pass"
    assert after["evidence"]["actions"] == ["edit"]
    assert fixed["summary"]["score"] == 100


def test_result_states():
    c = CATALOG["tool"]
    assert execute(c, "baseline", "x", supported=False)["outcome"] == "skipped"
    assert execute(c, "baseline", "x", observer=lambda *_: Ellipsis)["outcome"] == "inconclusive"

    def broken(*args):
        raise TimeoutError

    r = execute(c, "baseline", "x", observer=broken)
    assert r["outcome"] == "error"
    assert score([r], 1)["score"] is None


def test_cancel_and_tenant(store):
    j = jobs.create("a", "baseline")["id"]
    with pytest.raises(jobs.JobError) as err:
        jobs.detail("b", j)
    assert err.value.status == 404
    jobs.transition("a", j, "approve")
    task = jobs.claim()
    jobs.advance(*task)
    jobs.transition("a", j, "cancel")
    assert not jobs.advance(*task)
    assert len(jobs.detail("a", j)["checks"]) == 1
