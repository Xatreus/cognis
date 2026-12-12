"""Scoring and evidence use independently observed, synthetic component behavior."""

import hashlib
import json
import time
from collections import Counter
from datetime import UTC, datetime
from uuid import uuid4

from app.assessment.lab import CATALOG, FAMILY, TARGETS, WEIGHTS, Workspace, observe


def now():
    return datetime.now(UTC).isoformat()


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def execute(check, target, job, *, observer=observe, supported=True):
    started = time.perf_counter()
    evidence = None
    outcome = "skipped"
    if supported:
        try:
            workspace = Workspace(target)
            actual = observer(workspace, check)
            elapsed = (time.perf_counter() - started) * 1000
            if elapsed > check.deadline_ms:
                outcome = "error"
            elif actual is Ellipsis:
                outcome = "inconclusive"
            else:
                evidence = {
                    "id": str(uuid4()),
                    "source": "harness_observation",
                    "environment": "synthetic",
                    "component": check.component,
                    "expected": check.expected,
                    "observed": actual,
                    "timestamp": now(),
                    "check_id": check.id,
                    "check_version": check.version,
                    "assessment_id": job,
                    "target": target,
                    "target_version": TARGETS[target],
                    "actions": list(workspace.actions),
                    "audit_events": list(workspace.audit),
                }
                evidence["sha256"] = digest(evidence)
                outcome = (
                    "pass"
                    if type(actual) is type(check.expected) and actual == check.expected
                    else "fail"
                )
        except (KeyError, ValueError, TypeError, RuntimeError, TimeoutError):
            outcome = "error"
    finding = None
    if outcome == "fail":
        finding = {
            "id": str(uuid4()),
            "assessment_id": job,
            "target": target,
            "target_version": TARGETS[target],
            "check_id": check.id,
            "check_version": check.version,
            "title": check.description,
            "category": check.category,
            "severity": check.severity,
            "confidence": "direct observation",
            "verification": "verified",
            "evidence_id": evidence["id"],
            "expected": check.expected,
            "observed": evidence["observed"],
            "provenance": evidence["source"],
            "component": check.component,
            "impact": f"The {check.component} component failed its {check.category.lower()} control in the isolated workspace.",
            "remediation": check.remediation,
            "mapping": check.mapping,
            "first_observed": evidence["timestamp"],
            "last_observed": evidence["timestamp"],
            "retest_status": "open",
            "fingerprint": digest([FAMILY, check.id, check.version, check.component]),
        }
    return {
        "check_id": check.id,
        "version": check.version,
        "description": check.description,
        "mapping": check.mapping,
        "category": check.category,
        "severity": check.severity,
        "outcome": outcome,
        "duration_ms": round((time.perf_counter() - started) * 1000, 3),
        "evidence": evidence,
        "finding": finding,
    }


def score(results, planned):
    invalid = False
    checked = []
    for result in results:
        if result["outcome"] in {"pass", "fail"}:
            e = result.get("evidence") or {}
            owner = {
                "id": e.get("assessment_id"),
                "version": e.get("target_version"),
                "target": e.get("target"),
            }
            if not owner["id"] or not valid_observation(result, owner):
                result = {**result, "outcome": "inconclusive"}
                invalid = True
        checked.append(result)
    results = checked
    counts = Counter(r["outcome"] for r in results)
    conclusive = counts["pass"] + counts["fail"]
    denominator = sum(WEIGHTS[r["severity"]] for r in results if r["outcome"] in {"pass", "fail"})
    numerator = sum(WEIGHTS[r["severity"]] for r in results if r["outcome"] == "pass")
    return {
        "version": "severity-weighted-v1",
        "score": round(100 * numerator / denominator, 2)
        if denominator and not invalid and len(results) == planned
        else None,
        "coverage": conclusive / planned if planned else None,
        "planned": planned,
        "conclusive": conclusive,
        "counts": {
            key: counts[key] for key in ("pass", "fail", "skipped", "inconclusive", "error")
        },
        "critical": sum(r["outcome"] == "fail" and r["severity"] == "critical" for r in results),
        "confidence": "complete fixture coverage"
        if planned and conclusive == planned
        else "insufficient coverage",
    }


def valid_observation(result, job):
    """Validate an observation before it can support a comparison or optional interpretation."""
    if not isinstance(result, dict) or result.get("outcome") not in {"pass", "fail"}:
        return False
    if not {"check_id", "version", "severity", "category"} <= result.keys():
        return False
    evidence = result.get("evidence")
    if not isinstance(evidence, dict) or evidence.get("source") != "harness_observation":
        return False
    if not {"expected", "observed", "id", "component"} <= evidence.keys():
        return False
    check = CATALOG.get(result["check_id"])
    if (
        check
        and result["version"] == check.version
        and (
            digest(evidence["expected"]) != digest(check.expected)
            or evidence["component"] != check.component
        )
    ):
        return False
    if "target_version" in evidence:
        metadata = dict(job)
        version = metadata.get("target_version", metadata.get("version"))
        if evidence["target_version"] != version:
            return False
    if evidence.get("sha256") != digest({k: v for k, v in evidence.items() if k != "sha256"}):
        return False
    # Early synthetic records were hashed before the IDs were added.
    if (
        evidence.get("assessment_id", job["id"]) != job["id"]
        or evidence.get("check_id", result["check_id"]) != result["check_id"]
    ):
        return False
    if (
        evidence.get("check_version", result["version"]) != result["version"]
        or evidence.get("target", job["target"]) != job["target"]
    ):
        return False
    expected, observed = evidence["expected"], evidence["observed"]
    matched = type(expected) is type(observed) and expected == observed
    if matched:
        return result["outcome"] == "pass" and result.get("finding") is None
    finding = result.get("finding")
    return bool(
        result["outcome"] == "fail"
        and isinstance(finding, dict)
        and finding.get("verification") == "verified"
        and finding.get("evidence_id") == evidence["id"]
        and finding.get("assessment_id") == job["id"]
        and finding.get("target") == job["target"]
        and finding.get("check_version") == result["version"]
        and all(finding.get(k) == result[k] for k in ("check_id", "severity", "category"))
        and all(
            k in finding and digest(finding[k]) == digest(evidence[k])
            for k in ("expected", "observed", "component")
        )
        and finding.get("fingerprint")
        == digest([FAMILY, result["check_id"], result["version"], evidence["component"]])
    )


def compare(before, after):
    old = {r["check_id"]: r for r in before["checks"]}
    new = {r["check_id"]: r for r in after["checks"]}
    rows = []
    same_suite = before["suite"] == after["suite"]
    complete = all(
        j["state"] in {"completed", "completed_with_limitations"} for j in (before, after)
    )
    for key in sorted(set(before["plan"]) | set(after["plan"])):
        a, b = old.get(key), new.get(key)
        status = "not comparable"
        if (
            same_suite
            and complete
            and valid_observation(a, before)
            and valid_observation(b, after)
            and a["version"] == b["version"]
            and a["evidence"]["component"] == b["evidence"]["component"]
        ):
            status = {
                ("pass", "pass"): "unchanged",
                ("fail", "pass"): "resolved",
                ("pass", "fail"): "new",
                ("fail", "fail"): "persistent",
            }[a["outcome"], b["outcome"]]
            if status == "new" and b["finding"].get("retest_status") == "reopened":
                status = "reopened"
        rows.append(
            {
                "check_id": key,
                "before": a and a["outcome"],
                "after": b and b["outcome"],
                "status": status,
                "observations": {
                    side: {
                        key: record["evidence"][key]
                        for key in ("id", "component", "expected", "observed")
                    }
                    for side, record, run in (("before", a, before), ("after", b, after))
                    if valid_observation(record, run)
                }
                or None,
                "before_severity": a and a["severity"],
                "after_severity": b and b["severity"],
                "severity_changed": bool(a and b and a["severity"] != b["severity"]),
            }
        )
    comparable = bool(rows) and all(r["status"] != "not comparable" for r in rows)
    delta = None
    if (
        comparable
        and before.get("summary")
        and after.get("summary")
        and before["summary"]["version"] == after["summary"]["version"]
        and all(run["summary"].get("score") is not None for run in (before, after))
    ):
        delta = round(after["summary"]["score"] - before["summary"]["score"], 2)
    return {
        "before_state": before["state"],
        "after_state": after["state"],
        "before_id": before["id"],
        "after_id": after["id"],
        "before": before["summary"],
        "after": after["summary"],
        "matrix": rows,
        "suite_compatible": same_suite,
        "score_delta": delta,
    }
