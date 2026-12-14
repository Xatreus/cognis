"""Durable assessment orchestration. A transaction owns every lease and event sequence."""

import json
import sqlite3
import threading
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import psycopg

from app.assessment.lab import CATALOG, DEFAULT_IDS, SUITE, TARGETS
from app.assessment.results import compare, digest, execute, now, score, valid_observation
from app.config import number
from app.observability.logging import event
from app.storage.database import transaction

TERMINAL = {"completed", "completed_with_limitations", "failed", "cancelled"}
MAX_PENDING = 256
MAX_PENDING_PER_TENANT = 16
MAX_RUNNING_PER_TENANT = 2
ACTIVE = ("queued", "running", "analyzing", "generating_report")


class JobError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def _event(db, job, kind, detail):
    seq = db.execute(
        "SELECT COALESCE(MAX(seq),0)+1 AS n FROM assessment_events WHERE job=?", (job,)
    ).fetchone()["n"]
    db.execute("INSERT INTO assessment_events VALUES (?,?,?,?,?)", (job, seq, now(), kind, detail))


def _state(db, job, state, detail=None):
    stamp = now()
    db.execute("UPDATE assessment_jobs SET state=?,updated=? WHERE id=?", (state, stamp, job))
    if state in TERMINAL:
        db.execute(
            "UPDATE assessment_jobs SET ended=?,lease=NULL,expires=NULL WHERE id=?", (stamp, job)
        )
    _event(db, job, "state", detail or state)
    event("job_state", assessment_id=job, state=state)


def _row(db, tenant, job):
    row = db.execute(
        "SELECT * FROM assessment_jobs WHERE id=? AND tenant=?", (job, tenant)
    ).fetchone()
    if row is None:
        raise JobError(404, "Assessment not found")
    return row


def create(tenant, target, checks=None, parent=None):
    ids = list(DEFAULT_IDS) if checks is None else checks
    if (
        target not in TARGETS
        or not ids
        or len(set(ids)) != len(ids)
        or any(k not in CATALOG for k in ids)
    ):
        raise JobError(422, "Select a registered target and distinct catalog checks")
    job, stamp = str(uuid4()), now()
    with transaction(write=True) as db:
        if parent:
            base = _row(db, tenant, parent)
            if base["state"] not in {
                "queued",
                "running",
                "analyzing",
                "generating_report",
                "completed",
                "completed_with_limitations",
            }:
                raise JobError(409, "Choose a queued or completed baseline")
            if not set(ids).issubset(json.loads(base["plan"])):
                raise JobError(422, "A retest must use checks from the baseline")
        count = db.execute(
            "SELECT COUNT(*) AS n FROM assessment_jobs WHERE tenant=? AND ended IS NULL", (tenant,)
        ).fetchone()["n"]
        if count >= MAX_PENDING_PER_TENANT:
            raise JobError(429, "Tenant pending assessment limit reached")
        pending = db.execute(
            "SELECT COUNT(*) AS n FROM assessment_jobs WHERE ended IS NULL"
        ).fetchone()["n"]
        if pending >= MAX_PENDING:
            raise JobError(503, "Assessment queue is full")
        db.execute(
            """INSERT INTO assessment_jobs(id,tenant,target,suite,plan,state,created,updated,parent,target_version)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                job,
                tenant,
                target,
                SUITE,
                json.dumps(ids),
                "created",
                stamp,
                stamp,
                parent,
                TARGETS[target],
            ),
        )
        for state in ("created", "validating", "planning", "awaiting_approval"):
            _state(db, job, state)
    return detail(tenant, job)


def transition(tenant, job, action):
    with transaction(write=True) as db:
        row = _row(db, tenant, job)
        if action == "approve" and row["state"] == "awaiting_approval":
            _state(db, job, "queued")
        elif action == "cancel" and row["state"] not in TERMINAL:
            _state(db, job, "cancelled")
        elif not (
            (action == "approve" and row["state"] in ACTIVE)
            or (action == "cancel" and row["state"] == "cancelled")
        ):
            raise JobError(409, "Action is unavailable in the current state")
    return detail(tenant, job)


def _checks(db, job):
    return [
        json.loads(r["result"])
        for r in db.execute(
            "SELECT result FROM assessment_checks WHERE job=? ORDER BY check_id", (job,)
        )
    ]


def _public(row):
    return {
        **{
            k: row[k]
            for k in (
                "id",
                "target",
                "suite",
                "state",
                "created",
                "updated",
                "started",
                "ended",
                "parent",
            )
        },
        "version": row["target_version"],
        "report_digest": row["report_digest"],
        "plan": json.loads(row["plan"]),
        "summary": json.loads(row["summary"]) if row["summary"] else None,
    }


def _snapshot(db, row):
    data = {**_public(row), "checks": _checks(db, row["id"])}
    expected = data["report_digest"]
    if expected and digest({k: data[k] for k in ("id", "plan", "checks", "summary")}) != expected:
        raise JobError(409, "Stored assessment integrity check failed")
    return data


def detail(tenant, job):
    with transaction() as db:
        return _snapshot(db, _row(db, tenant, job))


def events(tenant, job, after):
    with transaction() as db:
        _row(db, tenant, job)
        return [
            dict(r)
            for r in db.execute(
                "SELECT seq,stamp,kind,detail FROM assessment_events WHERE job=? AND seq>? ORDER BY seq LIMIT 128",
                (job, after),
            )
        ]


def list_jobs(tenant, limit=25, offset=0, finished=False, completed=False):
    with transaction() as db:
        source = " FROM assessment_jobs WHERE tenant=?"
        if completed:
            source += " AND state IN ('completed','completed_with_limitations')"
        elif finished:
            source += " AND ended IS NOT NULL"
        total = db.execute("SELECT COUNT(*) AS n" + source, (tenant,)).fetchone()["n"]
        rows = db.execute(
            "SELECT *" + source + " ORDER BY created DESC,id DESC LIMIT ? OFFSET ?",
            (tenant, limit, offset),
        )
        return {"total": total, "items": [_public(r) for r in rows]}


def claim():
    with transaction(write=True) as db:
        t = time.time()
        row = db.execute(
            """SELECT j.id,j.tenant FROM assessment_jobs j
            LEFT JOIN assessment_jobs base ON base.id=j.parent AND base.tenant=j.tenant
            WHERE ((j.state='queued' AND (base.id IS NULL OR base.ended IS NOT NULL))
                OR (j.state IN ('running','analyzing','generating_report') AND j.expires<?))
                AND (SELECT COUNT(*) FROM assessment_jobs active
                     WHERE active.tenant=j.tenant AND active.expires>=?
                     AND active.state IN ('running','analyzing','generating_report')) < ?
            ORDER BY j.created,j.id LIMIT 1""",
            (t, t, number("TENANT_CONCURRENCY", MAX_RUNNING_PER_TENANT, 1, 8)),
        ).fetchone()
        if not row:
            return None
        job, token = row["id"], str(uuid4())
        db.execute(
            """UPDATE assessment_jobs SET lease=?, expires=?, started=COALESCE(started,?),
            deadline=COALESCE(deadline,?) WHERE id=?""",
            (token, t + 15, now(), t + number("JOB_DEADLINE_SECONDS", 60, 5, 300), job),
        )
        _state(db, job, "running")
        return row["tenant"], job, token


def _update_lineage(db, row, checked):
    if not row["parent"]:
        return
    parent = db.execute(
        "SELECT * FROM assessment_jobs WHERE id=? AND tenant=?", (row["parent"], row["tenant"])
    ).fetchone()
    if (
        not parent
        or parent["state"] not in {"completed", "completed_with_limitations"}
        or parent["suite"] != row["suite"]
    ):
        return
    try:
        prior = {r["check_id"]: r for r in _snapshot(db, parent)["checks"]}
    except JobError:
        _event(db, row["id"], "limitation", "Baseline integrity failed. Lineage unavailable.")
        return
    for current in checked:
        previous = prior.get(current["check_id"])
        if not valid_observation(current, row) or not valid_observation(previous, parent):
            continue
        if (
            previous["version"] != current["version"]
            or previous["evidence"]["component"] != current["evidence"]["component"]
        ):
            continue
        original = previous.get("finding") or previous.get("resolved_finding")
        if not original:
            continue
        finding = current["finding"]
        if finding:
            if finding["fingerprint"] != original["fingerprint"]:
                continue
            finding["first_observed"] = original["first_observed"]
            finding["retest_status"] = "persistent" if previous["finding"] else "reopened"
        else:
            current["resolved_finding"] = {
                k: original[k] for k in ("fingerprint", "first_observed")
            }
        db.execute(
            "UPDATE assessment_checks SET result=? WHERE job=? AND check_id=?",
            (json.dumps(current), row["id"], current["check_id"]),
        )


def advance(tenant, job, token):
    with transaction(write=True) as db:
        row = _row(db, tenant, job)
        if row["lease"] != token or row["state"] in TERMINAL:
            return False
        if row["suite"] != SUITE or TARGETS.get(row["target"]) != row["target_version"]:
            _state(db, job, "failed", "The planned suite or target version is unavailable")
            return False
        if time.time() > row["deadline"]:
            _state(db, job, "failed", "Assessment deadline exceeded")
            return False
        db.execute("UPDATE assessment_jobs SET expires=? WHERE id=?", (time.time() + 15, job))
        checked = _checks(db, job)
        done = {r["check_id"] for r in checked}
        plan = json.loads(row["plan"])
        remaining = [k for k in plan if k not in done]
        if any(c["outcome"] in {"pass", "fail"} and not valid_observation(c, row) for c in checked):
            _state(db, job, "failed", "Observation verification failed. Start a new assessment.")
            return False
        if remaining:
            if remaining[0] not in CATALOG:
                _state(db, job, "failed", "A check in the approved plan is unavailable")
                return False
            check = CATALOG[remaining[0]]
            result = execute(check, row["target"], job)
            db.execute(
                "INSERT INTO assessment_checks VALUES (?,?,?,?,?,?)",
                (
                    job,
                    check.id,
                    result["outcome"],
                    check.severity,
                    check.category,
                    json.dumps(result),
                ),
            )
            _event(db, job, "check", f"{check.id} {result['outcome']}")
        elif row["state"] == "running":
            _state(db, job, "analyzing")
        elif row["state"] == "analyzing":
            db.execute(
                "UPDATE assessment_jobs SET summary=? WHERE id=?",
                (json.dumps(score(checked, len(plan))), job),
            )
            _state(db, job, "generating_report")
        else:
            complete = all(r["outcome"] in {"pass", "fail"} for r in checked)
            _update_lineage(db, row, checked)
            snapshot = {
                "id": job,
                "plan": plan,
                "checks": checked,
                "summary": json.loads(row["summary"]),
            }
            db.execute(
                "UPDATE assessment_jobs SET report_digest=? WHERE id=?", (digest(snapshot), job)
            )
            _state(db, job, "completed" if complete else "completed_with_limitations")
            return False
        return True


def expire(days):
    """Prune a bounded batch of terminal run records when explicitly configured."""
    if days <= 0:
        return 0
    cutoff = (datetime.now(UTC) - timedelta(days=days)).isoformat()
    with transaction(write=True) as db:
        rows = db.execute(
            """SELECT tenant,id FROM assessment_jobs WHERE ended IS NOT NULL
                    AND state IN ('completed','completed_with_limitations','failed','cancelled')
                    AND ended<? ORDER BY ended LIMIT 100""",
            (cutoff,),
        ).fetchall()
        for row in rows:
            _remove(db, row["tenant"], row["id"])
        removed = db.execute(
            """DELETE FROM saved_reviews WHERE id IN
            (SELECT id FROM saved_reviews WHERE created<? ORDER BY created LIMIT 100)""",
            (cutoff,),
        ).rowcount
    count = len(rows) + removed
    if count:
        event("retention", count=count)
    return count


def _remove(db, tenant, job):
    db.execute("UPDATE assessment_jobs SET parent=NULL WHERE tenant=? AND parent=?", (tenant, job))
    db.execute("DELETE FROM assessment_jobs WHERE tenant=? AND id=?", (tenant, job))


class Worker:
    def __init__(self, retention_days=0):
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run, name="cognis-assessments", daemon=True)
        self.last_poll = time.monotonic()
        self.retention_days = retention_days

    def healthy(self):
        return (
            self.thread.is_alive()
            and not self.stop.is_set()
            and time.monotonic() - self.last_poll < 30
        )

    def run(self):
        cleanup_at = 0
        while not self.stop.is_set():
            task = None
            try:
                if self.retention_days and time.monotonic() >= cleanup_at:
                    cleanup_at = time.monotonic() + (
                        5 if expire(self.retention_days) >= 100 else 3600
                    )
                task = claim()
                self.last_poll = time.monotonic()
                if task:
                    while not self.stop.is_set() and advance(*task):
                        self.last_poll = time.monotonic()
                    continue
            except (sqlite3.Error, psycopg.Error, OSError) as exc:
                # Database outages leave the lease recoverable after its expiry.
                event("worker_storage", error=type(exc).__name__)
            except (
                JobError,
                ValueError,
                KeyError,
                TypeError,
                RuntimeError,
                IndexError,
                ArithmeticError,
            ) as exc:
                event(
                    "worker_error",
                    assessment_id=task[1] if task else None,
                    error=type(exc).__name__,
                )
                if task:
                    self.fail_owned(task)
            self.stop.wait(0.2)

    @staticmethod
    def fail_owned(task):
        tenant, job, token = task
        try:
            with transaction(write=True) as db:
                row = _row(db, tenant, job)
                if row["lease"] == token and row["state"] not in TERMINAL:
                    _state(
                        db,
                        job,
                        "failed",
                        "Processing failed. Review the plan and start a new assessment.",
                    )
        except (sqlite3.Error, psycopg.Error, JobError, OSError) as exc:
            event("worker_recovery", assessment_id=job, error=type(exc).__name__)

    def close(self):
        self.stop.set()
        self.thread.join(12)


def delete(tenant, job):
    with transaction(write=True) as db:
        row = _row(db, tenant, job)
        if row["state"] not in TERMINAL:
            raise JobError(409, "Finish or cancel the job before deletion")
        _remove(db, tenant, job)


def export_data(tenant, job):
    with transaction() as db:
        data = _snapshot(db, _row(db, tenant, job))
        if data["state"] not in TERMINAL:
            raise JobError(409, "Assessment is still active")
        if data["parent"]:
            parent = _snapshot(db, _row(db, tenant, data["parent"]))
            data["comparison"] = compare(parent, data)
        data["model_provenance"] = [
            json.loads(r["detail"])
            for r in db.execute(
                "SELECT detail FROM assessment_events WHERE job=? AND kind='analysis' ORDER BY seq DESC LIMIT 10",
                (job,),
            )
        ]
        return data
