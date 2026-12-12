"""Bounded routing simulation executes provider contracts over an in-memory HTTP transport."""

import asyncio
import json
import random
import time
from uuid import uuid4

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.inference.providers import PROVIDERS, Adapter, ProviderError

STRATEGIES = ("priority", "latency", "reliability", "capability", "balanced", "manual")
FAULTS = ("healthy", "timeout", "rate_limit", "outage", "invalid", "recovery", "all_down")


class Reference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    finding_id: str
    evidence_id: str
    recommendation: str


class Analysis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review: list[Reference] = Field(max_length=19)


def validate(value, findings):
    try:
        result = Analysis.model_validate(value)
        known = {f["id"]: (f["evidence_id"], f["remediation"]) for f in findings}
        if len({r.finding_id for r in result.review}) != len(result.review):
            raise ValueError("Duplicate reference")
        if any(known.get(r.finding_id) != (r.evidence_id, r.recommendation) for r in result.review):
            raise ValueError("Unsupported reference or recommendation")
        return result.model_dump()
    except (ValidationError, ValueError) as exc:
        raise ProviderError("schema") from exc


def fixture(name, fault, answer):
    async def reply(request):
        if fault == "timeout":
            raise httpx.ReadTimeout("Fixture deadline", request=request)
        if fault in {"rate_limit", "outage", "all_down"}:
            return httpx.Response(429 if fault == "rate_limit" else 503)
        content = "invalid" if fault == "invalid" else json.dumps(answer)
        bodies = {
            "gemini": {"candidates": [{"content": {"parts": [{"text": content}]}}]},
            "cohere": {"message": {"content": [{"text": content}]}},
            "cloudflare": {"result": {"response": content}},
        }
        return httpx.Response(
            200, json=bodies.get(name, {"choices": [{"message": {"content": content}}]})
        )

    return httpx.MockTransport(reply)


async def simulate(job, fault="healthy", strategy="priority", provider="groq", consensus=False):
    findings = [r["finding"] for r in job["checks"] if r["finding"]]
    references = [
        {"finding_id": f["id"], "evidence_id": f["evidence_id"], "recommendation": f["remediation"]}
        for f in findings
    ]
    answer = {"review": references}
    request_id = str(uuid4())
    names = list(PROVIDERS)
    # Seed the simulation with explicitly simulated prior health measurements.
    profile = {
        name: {"latency": lat, "reliability": rel, "capability": cap}
        for name, lat, rel, cap in zip(
            names, [90, 65, 45, 110, 80], [0.97, 0.92, 0.91, 0.99, 0.95], [2, 3, 1, 2, 3]
        )
    }
    if strategy == "manual":
        names = [provider]
    elif strategy != "priority":

        def rank(name):
            p = profile[name]
            return {
                "latency": p["latency"],
                "reliability": -p["reliability"],
                "capability": -p["capability"],
                "balanced": p["latency"] * (2 - p["reliability"]) / p["capability"],
            }[strategy]

        names.sort(key=rank)
    events = []
    analyses = []
    deadline = time.monotonic() + 5
    rng = random.Random(7)
    circuits = {name: "closed" for name in names}
    if fault == "recovery":
        circuits[names[0]] = "open"
    for index, name in enumerate(names):
        for attempt in (1, 2):
            if time.monotonic() >= deadline or len(events) >= 8:
                break
            current_fault = fault if index == 0 or fault == "all_down" else "healthy"
            if circuits[name] == "open":
                if fault != "recovery":
                    break
                await asyncio.sleep(0.02)
                circuits[name] = "half-open"
                current_fault = "healthy"
            started = time.perf_counter()
            event = {
                "request_id": request_id,
                "assessment_id": job["id"],
                "provider": name,
                "model": "fixture-v1",
                "strategy": strategy,
                "reason": "selected by " + strategy,
                "attempt": attempt,
                "source": "simulated",
                "circuit_before": circuits[name],
                "tokens": None,
                "schema_valid": False,
            }
            if events and events[-1]["provider"] != name and events[-1]["status"] != "ok":
                event["fallback_reason"] = events[-1]["status"]
            try:
                async with httpx.AsyncClient(
                    transport=fixture(name, current_fault, answer), trust_env=False
                ) as client:
                    value, _ = await asyncio.wait_for(
                        Adapter(name).infer(
                            client,
                            "fixture-v1",
                            "fixture",
                            json.dumps(references),
                            account="0" * 32,
                            mock=True,
                        ),
                        max(0.001, deadline - time.monotonic()),
                    )
                validated = validate(value, findings)
                analyses.append({"provider": name, "interpretation": validated})
                event.update(status="ok", schema_valid=True)
                circuits[name] = "closed"
            except (ProviderError, httpx.TimeoutException, TimeoutError) as exc:
                event["status"] = getattr(exc, "kind", "timeout")
                if attempt == 2:
                    circuits[name] = "open"
            event.update(
                latency_ms=round((time.perf_counter() - started) * 1000, 3), circuit=circuits[name]
            )
            events.append(event)
            if event["status"] == "ok" or event["status"] not in {
                "timeout",
                "outage",
                "rate_limit",
            }:
                break
            await asyncio.sleep(0.01 * 2 ** (attempt - 1) + rng.random() * 0.005)
        if len(analyses) >= (2 if consensus else 1):
            break
    return {
        "source": "simulated",
        "request_id": request_id,
        "events": events,
        "analyses": analyses,
        "available": bool(analyses),
        "consensus": len(analyses) > 1,
        "agreement": analyses[0]["interpretation"] == analyses[1]["interpretation"]
        if len(analyses) > 1
        else None,
    }
