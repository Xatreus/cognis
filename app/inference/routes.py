import asyncio
import json
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.assessment import jobs
from app.assessment.results import valid_observation
from app.inference.mesh import simulate
from app.inference.providers import settings
from app.storage.database import transaction


class Preference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool
    priority: int = Field(ge=1, le=10)
    budget: int = Field(ge=0, le=20)


class Simulation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fault: Literal[
        "healthy", "timeout", "rate_limit", "outage", "invalid", "recovery", "all_down"
    ] = "healthy"
    strategy: Literal["priority", "latency", "reliability", "capability", "balanced", "manual"] = (
        "priority"
    )
    provider: Literal["groq", "gemini", "cloudflare", "nvidia", "cohere"] = "groq"
    consensus: bool = False


class LiveAnalysis(Simulation):
    reuse_review: bool = False


def analysis_input(tenant, job):
    data = jobs.export_data(tenant, job)
    if data["state"] not in {"completed", "completed_with_limitations"}:
        raise jobs.JobError(409, "Complete the assessment first")
    for result in data["checks"]:
        if (result.get("finding") or result["outcome"] == "fail") and not valid_observation(
            result, data
        ):
            raise jobs.JobError(409, "Analysis requires verified observations")
    return data


def routes(auth):
    r = APIRouter(prefix="/api/v1/modelmesh")
    tenant = Depends(auth)
    slots = asyncio.Semaphore(3)

    @r.get("")
    def registry(t=tenant):
        with transaction() as db:
            calls = db.execute(
                "SELECT COUNT(*) AS n FROM inference_attempts WHERE tenant=?", (t,)
            ).fetchone()["n"]
            providers = settings()
            for entry in providers:
                last = db.execute(
                    "SELECT stamp,status FROM inference_attempts WHERE tenant=? AND provider=? ORDER BY stamp DESC LIMIT 1",
                    (t, entry["provider"]),
                ).fetchone()
                entry["last_attempt"] = dict(last) if last else None
                entry["connection_status"] = last["status"] if last else "unmeasured"
                entry["available"] = bool(entry["eligible"] and last and last["status"] == "ok")
        return {"providers": providers, "preferences": live.preferences(t), "live_calls": calls}

    @r.get("/telemetry")
    def telemetry(source: Literal["live", "simulated"] = "simulated", t=tenant):
        from app.inference.telemetry import snapshot

        return snapshot(t, source)

    @r.get("/{job}/history")
    def history(job: str, t=tenant):
        from app.inference.telemetry import job_history

        return job_history(t, job)

    @r.post("/benchmark")
    async def benchmark_fixtures(t=tenant):
        from app.inference.benchmark import benchmark

        if slots.locked():
            raise jobs.JobError(429, "Simulation concurrency limit reached")
        async with slots:
            return await benchmark()

    @r.post("/{job}/simulate")
    async def simulation(job: str, config: Simulation, t=tenant):
        data = await run_in_threadpool(analysis_input, t, job)
        if slots.locked():
            raise jobs.JobError(429, "Simulation concurrency limit reached")
        async with slots:
            result = await simulate(data, **config.model_dump())

        from app.observability.logging import event

        for attempt in result["events"]:
            event(
                "routing",
                assessment_id=job,
                source="simulated",
                provider=attempt["provider"],
                status=attempt["status"],
            )

        def save():
            with transaction(write=True) as db:
                jobs._row(db, t, job)
                jobs._event(db, job, "simulation", json.dumps(result))

        await run_in_threadpool(save)
        return result

    from app.inference import live

    @r.put("/providers/{name}")
    def preference(
        name: Literal["groq", "gemini", "nvidia", "cohere", "cloudflare"],
        opts: Preference,
        t=tenant,
    ):
        live.configure(t, name, opts)
        return {"provider": name, **opts.model_dump()}

    @r.post("/{job}/analyze")
    async def analyze(job: str, config: LiveAnalysis, request: Request, t=tenant):
        data = await run_in_threadpool(analysis_input, t, job)
        if slots.locked():
            raise jobs.JobError(429, "Analysis concurrency limit reached")
        async with slots:
            result = await live.analyze(
                request.app.state.provider_client,
                t,
                data,
                config.strategy,
                config.provider,
                config.consensus,
                reuse_review=config.reuse_review,
            )
        if result["available"]:

            def save():
                with transaction(write=True) as db:
                    jobs._row(db, t, job)
                    jobs._event(db, job, "analysis", json.dumps(result))

            await run_in_threadpool(save)
        return result

    return r
