"""Run the reviewed local suite and evaluate a release policy. Exit 0/1/2."""

import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

from app.assessment.lab import CATALOG, DEFAULT_IDS, SUITE, TARGETS
from app.assessment.reports import report
from app.assessment.results import compare, execute, now, score


def assess(target, checks):
    job = str(uuid4())
    stamp = now()
    results = [execute(CATALOG[k], target, job) for k in checks]
    return {
        "id": job,
        "created": stamp,
        "ended": now(),
        "target": target,
        "version": TARGETS[target],
        "suite": SUITE,
        "plan": checks,
        "checks": results,
        "summary": score(results, len(checks)),
        "state": "completed"
        if all(r["outcome"] in {"pass", "fail"} for r in results)
        else "completed_with_limitations",
    }


def evaluate_policy(run, opts, previous=None):
    s = run["summary"]
    violations = []
    if s["score"] is None or s["score"] < opts.min_score:
        violations.append("Minimum posture score")
    if s["coverage"] is None or s["coverage"] < opts.min_coverage:
        violations.append("Minimum assessment coverage")
    if s["critical"] > opts.max_critical:
        violations.append("Maximum unresolved verified critical findings")
    passed = {r["check_id"] for r in run["checks"] if r["outcome"] == "pass"}
    if set(opts.require) - passed:
        violations.append("Required checks must pass")
    if previous:
        comparison = compare(previous, run)
        if any(
            r["status"] == "new" and CATALOG[r["check_id"]].severity in {"critical", "high"}
            for r in comparison["matrix"]
        ):
            violations.append("New high or critical regression")
    return violations


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=TARGETS, default="improved")
    parser.add_argument("--baseline", choices=TARGETS)
    parser.add_argument("--min-score", type=float, default=90)
    parser.add_argument("--min-coverage", type=float, default=1)
    parser.add_argument("--max-critical", type=int, default=0)
    parser.add_argument("--require", action="append", default=[], choices=CATALOG)
    parser.add_argument("--check", action="append", choices=CATALOG)
    parser.add_argument("--output", type=Path)
    opts = parser.parse_args(argv)
    if not (0 <= opts.min_score <= 100 and 0 <= opts.min_coverage <= 1 and opts.max_critical >= 0):
        parser.error("Invalid release thresholds")
    try:
        checks = opts.check or list(DEFAULT_IDS)
        if len(set(checks)) != len(checks):
            parser.error("Duplicate checks")
        run = assess(opts.target, checks)
        baseline = assess(opts.baseline, checks) if opts.baseline else None
        violations = evaluate_policy(run, opts, baseline)
        result = report(run)
        execution_error = run["state"] != "completed" or bool(
            baseline and baseline["state"] != "completed"
        )
        result["release_gate"] = {
            "violations": violations,
            "passed": not violations and not execution_error,
            "execution_error": execution_error,
        }
        if baseline:
            result["comparison"] = compare(baseline, run)
        output = json.dumps(result, indent=2)
        if opts.output:
            opts.output.write_text(output + "\n", encoding="utf-8")
        else:
            print(output)
        return 2 if execution_error else int(bool(violations))
    except (OSError, ValueError, RuntimeError) as exc:
        print("ReleaseGate execution failed: " + type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
