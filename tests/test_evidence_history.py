import csv
import io
import json

import pytest

from app.assessment import jobs
from app.assessment.reports import render
from app.assessment.results import compare
from app.storage.database import transaction
from app.storage.evaluations import initialize_store


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("COGNIS_DATABASE_PATH", str(tmp_path / "history.db"))
    monkeypatch.delenv("COGNIS_DATABASE_URL", raising=False)
    initialize_store()


def run(target, parent=None):
    job = jobs.create("test", target, ["approval", "role"], parent)["id"]
    jobs.transition("test", job, "approve")
    task = jobs.claim()
    while jobs.advance(*task):
        pass
    return jobs.export_data("test", job)


def test_retest_lineage_and_reports(db):
    original = run("baseline")
    persistent = run("baseline", original["id"])
    fixed = run("improved", persistent["id"])
    reopened = run("baseline", fixed["id"])
    assert persistent["checks"][0]["finding"]["retest_status"] == "persistent"
    assert fixed["comparison"]["matrix"][0]["status"] == "resolved"
    assert reopened["comparison"]["matrix"][0]["status"] == "reopened"
    assert (
        reopened["checks"][0]["finding"]["first_observed"]
        == original["checks"][0]["finding"]["first_observed"]
    )
    for fmt in ("json", "html", "csv"):
        text, _ = render(reopened, fmt)
        assert reopened["checks"][0]["evidence"]["id"] in text
        assert "reopened" in text
    csv_rows = list(csv.DictReader(io.StringIO(render(reopened, "csv")[0])))
    assert len(csv_rows) == 1
    assert json.loads(render(reopened, "json")[0])["summary"] == reopened["summary"]
    assert "@media print" in render(reopened, "html")[0]


def test_missing_or_altered_evidence_cannot_close_finding(db):
    before = run("baseline")
    after = run("improved")
    after["checks"][0]["evidence"]["observed"] = 99
    assert compare(before, after)["matrix"][0]["status"] == "not comparable"
    with transaction(write=True) as conn:
        conn.execute(
            "UPDATE assessment_checks SET result=? WHERE job=? AND check_id='approval'",
            (json.dumps(after["checks"][0]), after["id"]),
        )
    with pytest.raises(jobs.JobError, match="integrity"):
        jobs.export_data("test", after["id"])


def test_retest_scope_and_report_escaping(db):
    before = run("baseline")
    with pytest.raises(jobs.JobError, match="baseline"):
        jobs.create("test", "improved", ["schema"], before["id"])
    before["checks"][0]["finding"]["title"] = "<fixture>"
    assert "&lt;fixture&gt;" in render(before, "html")[0]


def test_filtered_findings_and_metrics_share_scope(db):
    from app.assessment import queries

    base = run("baseline")
    run("improved", base["id"])
    assert queries.metrics("test", target="baseline")["total"] == 1
    assert queries.metrics("test", target="improved")["severity"] == {}
    result = queries.findings("test", 20, 0, target="baseline", mapping="ASI09", status="resolved")
    assert result["total"] == 1
    assert queries.findings("test", 20, 0, status="open")["total"] == 0
    assert queries.findings("other", 20, 0, status="resolved")["total"] == 0
    assert queries.findings("test", 20, 1)["items"] == []


def test_altered_retest_cannot_appear_resolved_in_history(db):
    from app.assessment import queries

    base = run("baseline")
    child = run("improved", base["id"])
    assert queries.findings("test", 10, 0, status="resolved")["total"] == 1
    altered = child["checks"][0]
    altered["evidence"]["observed"] = 42
    with transaction(write=True) as conn:
        conn.execute(
            "UPDATE assessment_checks SET result=? WHERE job=? AND check_id='approval'",
            (json.dumps(altered), child["id"]),
        )
    assert queries.findings("test", 10, 0, status="resolved")["total"] == 0
    assert queries.findings("test", 10, 0, status="open")["total"] == 1
    with pytest.raises(jobs.JobError, match="integrity"):
        jobs.detail("test", child["id"])
