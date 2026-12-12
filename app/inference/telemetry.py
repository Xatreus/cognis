"""Tenant-scoped summaries of observed attempts. Simulations have their own dataset."""

import json
from collections import Counter, defaultdict
from math import ceil
from statistics import mean

from app.storage.database import transaction


def _summarize(events):
    latencies = sorted(e["latency_ms"] for e in events if e.get("latency_ms") is not None)
    tokens = [e["tokens"] for e in events if e.get("tokens") is not None]
    successes = sum(e["status"] == "ok" for e in events)

    def percentile(percent):
        if len(latencies) < 20:
            return None
        return latencies[ceil(len(latencies) * percent / 100) - 1]

    return {
        "attempts": len(events),
        "successes": successes,
        "failures": len(events) - successes,
        "errors": dict(Counter(e["status"] for e in events if e["status"] != "ok")),
        "mean_ms": round(mean(latencies), 3) if latencies else None,
        "p50_ms": percentile(50),
        "p95_ms": percentile(95),
        "tokens": sum(tokens) if tokens and len(tokens) == len(events) else None,
        "valid": sum(e.get("schema_valid") is True for e in events),
        "fallbacks": len({e["request_id"] for e in events if e.get("fallback_reason")}),
        "requests": len({e["request_id"] for e in events}),
    }


def snapshot(tenant, source):
    kind = "simulation" if source == "simulated" else "live_routing"
    events = []
    providers = defaultdict(list)
    with transaction() as db:
        rows = db.execute(
            """SELECT e.detail,e.stamp FROM assessment_events e
                 JOIN assessment_jobs j ON j.id=e.job WHERE j.tenant=? AND e.kind=?
                 ORDER BY e.stamp DESC,e.seq DESC LIMIT 250""",
            (tenant, kind),
        )
        for row in rows:
            data = json.loads(row["detail"])
            group = data["events"] if kind == "simulation" else [data]
            for event in reversed(group):
                if event.get("source") != source:
                    continue
                event["timestamp"] = row["stamp"]
                events.append(event)
                providers[event["provider"]].append(event)
    return {
        "source": source,
        "window": "Latest 250 saved routing records",
        **_summarize(events),
        "recent": events[:30],
        "providers": [
            {
                "name": name,
                **_summarize(items),
                "last_status": items[0]["status"],
                "circuit": items[0].get("circuit"),
                "model": items[0]["model"],
            }
            for name, items in providers.items()
        ],
    }


def job_history(tenant, job):
    """Summarize only this assessment's latest events, keeping live and mock sources distinct."""
    from app.assessment.jobs import _row

    counts = defaultdict(Counter)
    latest = None
    records = 0
    with transaction() as db:
        _row(db, tenant, job)
        rows = db.execute(
            """SELECT kind,detail FROM assessment_events WHERE job=? AND
               kind IN ('simulation','analysis','live_routing') ORDER BY seq DESC LIMIT 250""",
            (job,),
        )
        for row in rows:
            data = json.loads(row["detail"])
            kind = row["kind"]
            records += 1
            if kind in {"simulation", "analysis"} and latest is None:
                latest = data
            if kind == "analysis":
                # Successful live interpretations contain copies of the individual attempt events.
                continue
            attempts = data["events"] if kind == "simulation" else [data]
            source = "simulated" if kind == "simulation" else "live"
            for event in attempts:
                if event["source"] == source:
                    counts[event["provider"]][source] += 1
    return {
        "records": records,
        "window": "Latest 250 routing records for the selected assessment",
        "latest": latest,
        "providers": [
            {"name": name, "simulated": totals["simulated"], "live": totals["live"]}
            for name, totals in sorted(counts.items())
        ],
    }
