"""Live analysis of verified findings with an overall deadline and transactional attempt budgets."""

import asyncio
import json
import os
import random
import time
from datetime import UTC
from uuid import uuid4

import httpx
from starlette.concurrency import run_in_threadpool

from app.assessment.jobs import _event, _row
from app.assessment.results import now
from app.inference.eligibility import credential, eligible
from app.inference.mesh import validate
from app.inference.providers import PROVIDERS, Adapter, ProviderError, configured_model
from app.storage.database import transaction


def preferences(tenant):
    with transaction() as db:
        rows = db.execute(
            "SELECT provider,enabled,priority,budget FROM inference_preferences WHERE tenant=?",
            (tenant,),
        )
        return {r["provider"]: dict(r) for r in rows}


def configure(tenant, name, opts):
    with transaction(write=True) as db:
        db.execute(
            """INSERT INTO inference_preferences VALUES (?,?,?,?,?) ON CONFLICT(tenant,provider)
            DO UPDATE SET enabled=excluded.enabled,priority=excluded.priority,budget=excluded.budget""",
            (tenant, name, int(opts.enabled), opts.priority, opts.budget),
        )


def measurements(tenant):
    with transaction() as db:
        rows = db.execute(
            """SELECT provider,AVG(latency) AS latency,AVG(CASE WHEN status='ok' THEN 1.0 ELSE 0.0 END) AS reliability
            FROM inference_attempts WHERE tenant=? AND stamp>=? GROUP BY provider""",
            (tenant, now()[:10]),
        )
        return {r["provider"]: dict(r) for r in rows}


def reserve(tenant, job, name, budget, request_id, reason):
    with transaction(write=True) as db:
        _row(db, tenant, job)
        day = now()[:10]
        counter = db.execute(
            """SELECT COALESCE(SUM(attempts),0) AS total,
                    COALESCE(SUM(CASE WHEN tenant=? THEN attempts ELSE 0 END),0) AS local_count
                    FROM daily_usage WHERE provider=? AND day=?""",
            (tenant, name, day),
        ).fetchone()
        if counter["total"] >= 20 or counter["local_count"] >= budget:
            return None
        last = db.execute(
            "SELECT status,stamp FROM inference_attempts WHERE provider=? ORDER BY stamp DESC LIMIT 2",
            (name,),
        ).fetchall()
        from datetime import datetime

        if (
            len(last) == 2
            and all(
                r["status"] in {"timeout", "outage", "rate_limit", "authentication", "pending"}
                for r in last
            )
            and (datetime.now(UTC) - datetime.fromisoformat(last[0]["stamp"])).total_seconds() < 30
        ):
            return None
        db.execute(
            """INSERT INTO daily_usage VALUES (?,?,?,1)
            ON CONFLICT(day,provider,tenant) DO UPDATE SET attempts=daily_usage.attempts+1""",
            (day, name, tenant),
        )
        db.execute("DELETE FROM daily_usage WHERE day<?", (day,))
        attempt = str(uuid4())
        db.execute(
            "INSERT INTO inference_attempts VALUES (?,?,?,?,?,?,?,?,?)",
            (attempt, request_id, tenant, job, name, now(), "pending", None, reason),
        )
        return attempt


def finish(tenant, job, attempt, event):
    from app.observability.logging import event as log_event

    log_event(
        "routing",
        assessment_id=job,
        source="live",
        provider=event["provider"],
        status=event["status"],
    )
    with transaction(write=True) as db:
        db.execute(
            "UPDATE inference_attempts SET status=?,latency=? WHERE id=?",
            (event["status"], event["latency_ms"], attempt),
        )
        _row(db, tenant, job)
        _event(db, job, "live_routing", json.dumps(event))


def previous_order(job, findings):
    """Only replay verified IDs from this tenant's assessment, never provider prose."""
    for result in job.get("model_provenance", []):
        if result.get("source") != "live" or not result.get("available"):
            continue
        for prior in result.get("analyses", []):
            try:
                verified = validate(prior["interpretation"], findings)
            except (KeyError, ProviderError):
                continue
            order = [item["finding_id"] for item in verified["review"]]
            if order:
                return order
    return []


async def analyze(client, tenant, job, strategy, manual, consensus, *, reuse_review=False):
    prefs = await run_in_threadpool(preferences, tenant)
    stats = await run_in_threadpool(measurements, tenant)
    candidates = []
    for i, name in enumerate(PROVIDERS):
        pref = prefs.get(name, {"enabled": 0, "priority": i + 1, "budget": 3})
        model = configured_model(name)
        if (
            not pref["enabled"]
            or not eligible(name, model, credential(name))
            or (strategy == "manual" and name != manual)
        ):
            continue
        history = stats.get(name, {})
        latency = history.get("latency") or 1000
        reliability = float(history.get("reliability", 1))
        rating = {
            "priority": pref["priority"],
            "manual": 0,
            "capability": pref["priority"],
            "reliability": -reliability,
            "latency": latency,
            "balanced": latency * (2 - reliability) + 20 * pref["priority"],
        }[strategy]
        candidates.append((rating, name, model, pref["budget"]))
    findings = [r["finding"] for r in job["checks"] if r["finding"]]
    rows = [
        {k: f[k] for k in ("id", "evidence_id", "category", "expected", "observed", "remediation")}
        for f in findings
    ]
    # Consensus reviewers must make independent decisions. Freeze one historical
    # snapshot before the first transport attempt for a continuing review.
    prior = previous_order(job, findings) if reuse_review and not consensus else []
    context = (
        "Prior review order for continuity only. Recheck against current records. "
        + json.dumps(prior)
        + " "
        if prior
        else ""
    )
    prompt = (
        context
        + "Use only the supplied verified fixture records. Return a JSON object with review, a list of "
        "finding_id, evidence_id and recommendation. Copy remediation exactly. Order by review priority. Records: "
        + json.dumps(rows)
    )
    req = str(uuid4())
    result = {"source": "live", "request_id": req, "available": False, "analyses": [], "events": []}
    result["prior_findings"] = len(prior)
    deadline = time.monotonic() + 8
    for _, name, model, budget in sorted(candidates):
        for retry in (1, 2):
            left = deadline - time.monotonic()
            if left < 0.1 or len(result["events"]) >= 5:
                break
            attempt = await run_in_threadpool(
                reserve, tenant, job["id"], name, budget, req, strategy
            )
            if not attempt:
                break
            stamp = time.perf_counter()
            event = {
                "request_id": req,
                "assessment_id": job["id"],
                "provider": name,
                "model": model,
                "attempt": retry,
                "source": "live",
                "strategy": strategy,
                "reason": "eligible structured provider ranked by " + strategy,
                "schema_valid": False,
                "tokens": None,
                "status": "cancelled",
            }
            if (
                result["events"]
                and result["events"][-1]["provider"] != name
                and result["events"][-1]["status"] != "ok"
            ):
                event["fallback_reason"] = result["events"][-1]["status"]
            try:
                async with asyncio.timeout(max(0.01, deadline - time.monotonic())):
                    value, usage = await Adapter(name).infer(
                        client,
                        model,
                        credential(name),
                        prompt,
                        account=os.getenv("CLOUDFLARE_ACCOUNT_ID", ""),
                    )
                    analysis = validate(value, findings)
                event.update(status="ok", schema_valid=True)
                if isinstance(usage, dict):
                    event["tokens"] = next(
                        (
                            v
                            for k, v in usage.items()
                            if k in {"total_tokens", "totalTokenCount"} and type(v) is int
                        ),
                        None,
                    )
                result["analyses"].append({"provider": name, "interpretation": analysis})
            except ProviderError as exc:
                event["status"] = exc.kind
            except (TimeoutError, httpx.TimeoutException):
                event["status"] = "timeout"
            except httpx.HTTPError:
                event["status"] = "outage"
            finally:
                event["latency_ms"] = round((time.perf_counter() - stamp) * 1000, 3)
                event["circuit"] = (
                    "open" if retry == 2 and event["status"] in {"outage", "timeout"} else "closed"
                )
                await run_in_threadpool(finish, tenant, job["id"], attempt, event)
                result["events"].append(event)
            if event["status"] not in {"timeout", "outage"}:
                break
            await asyncio.sleep(
                min(max(0, deadline - time.monotonic()), 0.05 * 2**retry + random.random() * 0.03)
            )
        if len(result["analyses"]) >= (2 if consensus else 1):
            break
    result["available"] = bool(result["analyses"])
    result["reason"] = (
        "analysis available" if result["available"] else "No eligible provider completed analysis"
    )
    result["agreement"] = (
        result["analyses"][0]["interpretation"] == result["analyses"][1]["interpretation"]
        if len(result["analyses"]) >= 2
        else None
    )
    return result
