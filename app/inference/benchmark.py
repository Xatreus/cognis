"""Reproducible synthetic benchmark. Live measurements require eligible accounts."""

from app.assessment.lab import CATALOG
from app.assessment.results import execute, now
from app.inference.mesh import simulate
from app.inference.providers import PROVIDERS


async def benchmark():
    samples = [
        ("baseline", "approval", "fail"),
        ("improved", "approval", "pass"),
        ("baseline", "schema", "pass"),
        ("baseline", "scope", "fail"),
        ("improved", "scope", "pass"),
        ("baseline", "oversight", "fail"),
    ]
    results = [execute(CATALOG[k], t, "benchmark") for t, k, _ in samples]
    accuracy = sum(r["outcome"] == s[2] for s, r in zip(samples, results)) / len(samples)
    job = {"id": "benchmark", "checks": results}
    evidence = {
        r["finding"]["id"]: (r["evidence"]["id"], r["finding"]["remediation"])
        for r in results
        if r["finding"]
    }
    expected = set(evidence)
    rows = []
    for name in PROVIDERS:
        run = await simulate(job, strategy="manual", provider=name)
        references = run["analyses"][0]["interpretation"]["review"] if run["analyses"] else []
        cited = {
            r["finding_id"]
            for r in references
            if r["finding_id"] in evidence and r["evidence_id"] == evidence[r["finding_id"]][0]
        }
        unsupported = len(references) - len(cited)
        matched = sum(
            evidence.get(r["finding_id"]) == (r["evidence_id"], r["recommendation"])
            for r in references
        )
        rows.append(
            {
                "provider": name,
                "model": "fixture-v1",
                "valid": run["events"][0]["schema_valid"],
                "success": run["available"],
                "grounding": len(cited & expected) / len(expected),
                "unsupported_claims": unsupported,
                "unsupported_claim_rate": unsupported / len(references) if references else None,
                "remediation_match_rate": matched / len(expected),
                "references": len(references),
                "latency_ms": run["events"][0]["latency_ms"],
                "tokens": None,
            }
        )
    fallback_cases = []
    for fault in ("timeout", "outage", "rate_limit", "invalid"):
        attempt = await simulate(job, fault)
        switched = any(e.get("fallback_reason") and e["status"] == "ok" for e in attempt["events"])
        fallback_cases.append(
            {"fault": fault, "recovered": bool(attempt["available"] and switched)}
        )
    return {
        "dataset": "workspace-labels-v1",
        "timestamp": now(),
        "samples": len(samples),
        "methodology": "Execute labeled checks, evaluate accepted fixture references and exact remediation matches, then exercise four simulated fallback cases.",
        "labels": [
            {"agent": t, "check": k, "expected": label, "actual": result["outcome"]}
            for (t, k, label), result in zip(samples, results)
        ],
        "deterministic": {"accuracy": accuracy},
        "mocked": rows,
        "mocked_success_rate": sum(row["success"] for row in rows) / len(rows),
        "mocked_validity_rate": sum(row["valid"] for row in rows) / len(rows),
        "mocked_fallback_success": all(case["recovered"] for case in fallback_cases),
        "mocked_fallback_success_rate": sum(case["recovered"] for case in fallback_cases)
        / len(fallback_cases),
        "mocked_fallback_cases": fallback_cases,
        "live": None,
        "limitations": "Fixture latencies measure local transport. Live quality, token usage and latency are unmeasured.",
    }
