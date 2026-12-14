"""Read-only, tenant-scoped dashboard queries."""

import json
from collections import Counter

from app.assessment.frameworks import coverage
from app.assessment.jobs import TERMINAL, _public
from app.assessment.lab import CHECKS
from app.assessment.results import valid_observation
from app.storage.database import transaction


def query(tenant, target=None, since=None, until=None, suite=None):
    clauses = ["j.tenant=?"]
    values = [tenant]
    for field, value in (
        ("j.target=?", target),
        ("j.created>=?", since),
        ("j.created<=?", until),
        ("j.suite=?", suite),
    ):
        if value:
            clauses.append(field)
            values.append(value)
    return " AND ".join(clauses), values


def metrics(tenant, **filters):
    where, params = query(tenant, **filters)
    with transaction() as db:
        severity = Counter()
        categories = Counter()
        counts = Counter()
        states = {
            row["state"]: row["n"]
            for row in db.execute(
                f"SELECT j.state,COUNT(*) AS n FROM assessment_jobs j WHERE {where} GROUP BY j.state",
                params,
            )
        }
        seconds = (
            "EXTRACT(EPOCH FROM (CAST(j.ended AS TIMESTAMPTZ) - CAST(j.started AS TIMESTAMPTZ)))"
            if db.postgres
            else "(julianday(j.ended) - julianday(j.started)) * 86400.0"
        )
        duration = db.execute(
            f"""SELECT AVG({seconds}) AS average_seconds FROM assessment_jobs j
                WHERE {where} AND j.started IS NOT NULL AND j.ended IS NOT NULL""",
            params,
        ).fetchone()["average_seconds"]
        recent = [
            _public(row)
            for row in db.execute(
                f"SELECT j.* FROM assessment_jobs j WHERE {where} ORDER BY j.created DESC,j.id DESC LIMIT 6",
                params,
            )
        ]
        trends = []
        for r in db.execute(
            f"""SELECT j.id,j.target,j.created,j.summary,j.plan,j.suite FROM assessment_jobs j WHERE {where}
                AND j.state IN ('completed','completed_with_limitations') AND j.summary IS NOT NULL
                ORDER BY j.created DESC,j.id DESC LIMIT 100""",
            params,
        ):
            summary = json.loads(r["summary"])
            plan = sorted(json.loads(r["plan"]))
            trends.append(
                {
                    "id": r["id"],
                    "at": r["created"],
                    "target": r["target"],
                    "score": summary["score"],
                    "scope": [r["suite"], *plan],
                    "planned": len(plan),
                    "coverage": summary["coverage"],
                    "critical": summary["critical"],
                    "confidence": summary["confidence"],
                }
            )
        trends.reverse()
        conclusive = []
        for r in db.execute(
            f"""SELECT c.check_id,c.severity,c.category,c.outcome,COUNT(*) AS n FROM assessment_checks c
            JOIN assessment_jobs j ON c.job=j.id WHERE {where} GROUP BY c.check_id,c.severity,c.category,c.outcome""",
            params,
        ):
            counts[r["outcome"]] += r["n"]
            if r["outcome"] in {"pass", "fail"}:
                conclusive.append(r)
            if r["outcome"] == "fail":
                severity[r["severity"]] += r["n"]
                categories[r["category"]] += r["n"]
        regressions = db.execute(
            f"""SELECT j.id,j.parent,j.target,c.category,c.severity FROM assessment_jobs j
            JOIN assessment_jobs parent ON parent.id=j.parent AND parent.tenant=j.tenant AND parent.suite=j.suite
            JOIN assessment_checks c ON c.job=j.id
            JOIN assessment_checks b ON b.job=parent.id AND b.check_id=c.check_id
            WHERE {where} AND j.state IN ('completed','completed_with_limitations')
            AND parent.state IN ('completed','completed_with_limitations') AND b.outcome='pass' AND c.outcome='fail'
            ORDER BY j.created DESC,j.id,c.check_id LIMIT 6""",
            params,
        ).fetchall()
    return {
        "total": sum(states.values()),
        "states": states,
        "active": sum(n for s, n in states.items() if s not in TERMINAL),
        "recent": recent,
        "latest": trends[-1] if trends else None,
        "trend": list(trends),
        "severity": severity,
        "categories": categories,
        "frameworks": coverage(conclusive)["risks"],
        "regressions": [dict(r) for r in regressions],
        "counts": counts,
        "average_seconds": float(duration) if duration is not None else None,
    }


def findings(
    tenant,
    limit,
    offset,
    severity=None,
    category=None,
    target=None,
    search=None,
    mapping=None,
    status=None,
    sort="recent",
    since=None,
    until=None,
    suite=None,
):
    where, params = query(tenant, target, since, until, suite)
    where += " AND c.outcome='fail'"
    for name, value in (("c.severity", severity), ("c.category", category)):
        if value:
            where += " AND " + name + "=?"
            params.append(value)
    if mapping or search:
        keys = [
            c.id
            for c in CHECKS
            if (not mapping or mapping == c.mapping)
            and (
                not search
                or search.casefold()
                in (c.id + " " + c.description + " " + c.category + " " + c.remediation).casefold()
            )
        ]
        if not keys:
            return {"total": 0, "items": []}
        where += " AND c.check_id IN (" + ",".join("?" for _ in keys) + ")"
        params.extend(keys)
    order = {
        "recent": "o.created DESC",
        "oldest": "o.created ASC",
        "category": "o.category ASC",
        "severity": "CASE o.severity WHEN 'critical' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 ELSE 4 END",
    }[sort]
    # Recheck both observations before treating a follow-up as a resolution.
    # Filter by the verified status before applying pagination and counting rows.
    source = f"""WITH observations AS (
        SELECT c.result,c.check_id,c.category,c.severity,j.created,j.id,j.target,j.target_version,
         (SELECT child.id FROM assessment_jobs child JOIN assessment_checks followup ON followup.job=child.id
          WHERE child.parent=j.id AND child.tenant=j.tenant AND child.suite=j.suite
          AND j.state IN ('completed','completed_with_limitations')
          AND child.state IN ('completed','completed_with_limitations') AND followup.check_id=c.check_id
          AND followup.outcome IN ('pass','fail') ORDER BY child.created DESC,child.id DESC LIMIT 1) AS retest
        FROM assessment_checks c JOIN assessment_jobs j ON c.job=j.id WHERE {where})
        SELECT o.*,f.result AS followup,child.target AS next_target,child.target_version AS next_version
        FROM observations o LEFT JOIN assessment_checks f ON f.job=o.retest AND f.check_id=o.check_id
        LEFT JOIN assessment_jobs child ON child.id=o.retest
        ORDER BY {order},o.id,o.check_id"""
    total = 0
    items = []
    with transaction() as db:
        for row in db.execute(source, params):
            result = json.loads(row["result"])
            if not valid_observation(result, row) or result["outcome"] != "fail":
                continue
            review = "open"
            if row["followup"]:
                followup = json.loads(row["followup"])
                child = {
                    "id": row["retest"],
                    "target": row["next_target"],
                    "version": row["next_version"],
                }
                if (
                    valid_observation(followup, child)
                    and followup["check_id"] == result["check_id"]
                    and followup["version"] == result["version"]
                    and followup["evidence"]["component"] == result["evidence"]["component"]
                ):
                    if followup["outcome"] == "fail":
                        review = "persistent"
                    elif (
                        followup.get("resolved_finding", {}).get("fingerprint")
                        == result["finding"]["fingerprint"]
                    ):
                        review = "resolved"
            if status and status != review:
                continue
            if offset <= total < offset + limit:
                result.update(review=review, latest_retest=row["retest"])
                items.append(result)
            total += 1
    return {"total": total, "items": items}
