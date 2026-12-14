import asyncio
import json
from dataclasses import asdict
from typing import Literal

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.assessment import jobs, queries
from app.assessment.lab import CHECKS, DEFAULT_IDS, SUITE, TARGETS
from app.assessment.reports import render
from app.assessment.results import compare
from app.config import mode


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: Literal["baseline", "improved", "resilience"] = "baseline"
    suite: Literal["agent-policy-v1"] = SUITE
    checks: list[str] | None = Field(default=None, min_length=1, max_length=len(CHECKS))


def routes(auth):
    r = APIRouter(prefix="/api/v1")
    tenant = Depends(auth)

    @r.get("/catalog")
    def catalog(request: Request, t=tenant):
        return {
            "targets": TARGETS,
            "suite": SUITE,
            "checks": [asdict(c) for c in CHECKS],
            "defaults": DEFAULT_IDS,
            "mode": mode(),
            "retention_days": request.app.state.admission.policy.retention_days,
        }

    @r.post("/assessments", status_code=201)
    def create(plan: Plan, t=tenant):
        return jobs.create(t, plan.target, plan.checks)

    @r.get("/assessments")
    def history(
        limit: int = Query(25, ge=1, le=100),
        offset: int = Query(0, ge=0),
        finished: bool = False,
        completed: bool = False,
        t=tenant,
    ):
        return jobs.list_jobs(t, limit, offset, finished, completed)

    @r.get("/assessments/{job}")
    def assessment(job: str, t=tenant):
        return jobs.detail(t, job)

    @r.post("/assessments/{job}/approve")
    def approve(job: str, t=tenant):
        return jobs.transition(t, job, "approve")

    @r.post("/assessments/{job}/cancel")
    def cancel(job: str, t=tenant):
        return jobs.transition(t, job, "cancel")

    @r.post("/assessments/{job}/retest", status_code=201)
    def retest(job: str, plan: Plan, t=tenant):
        previous = jobs.detail(t, job)
        return jobs.create(t, plan.target, plan.checks or previous["plan"], job)

    @r.get("/assessments/{job}/events")
    def events(job: str, after: int = Query(0, ge=0), t=tenant):
        return jobs.events(t, job, after)

    @r.get("/assessments/{job}/stream")
    async def stream(
        job: str, after: int = Query(0, ge=0), last_event_id: int = Header(0, ge=0), t=tenant
    ):
        await run_in_threadpool(jobs.detail, t, job)

        async def generate():
            cursor = max(after, last_event_id)
            while True:
                rows = await run_in_threadpool(jobs.events, t, job, cursor)
                for row in rows:
                    cursor = row["seq"]
                    yield f"id: {cursor}\ndata: {json.dumps(row)}\n\n"
                state = (await run_in_threadpool(jobs.detail, t, job))["state"]
                if state in jobs.TERMINAL and not rows:
                    return
                yield ": heartbeat\n\n"
                await asyncio.sleep(0.35)

        return StreamingResponse(
            generate(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
        )

    @r.get("/metrics")
    def metrics(
        target: str | None = None,
        since: str | None = None,
        until: str | None = None,
        suite: str | None = None,
        t=tenant,
    ):
        return queries.metrics(t, target=target, since=since, until=until, suite=suite)

    @r.get("/findings")
    def findings(
        limit: int = Query(25, ge=1, le=100),
        offset: int = Query(0, ge=0),
        severity: str | None = None,
        category: str | None = None,
        target: str | None = None,
        search: str | None = None,
        mapping: str | None = None,
        status: Literal["", "open", "persistent", "resolved"] = "",
        sort: Literal["recent", "oldest", "severity", "category"] = "recent",
        since: str | None = None,
        until: str | None = None,
        suite: str | None = None,
        t=tenant,
    ):
        return queries.findings(
            t,
            limit,
            offset,
            severity,
            category,
            target,
            search,
            mapping,
            status,
            sort,
            since,
            until,
            suite,
        )

    @r.get("/compare")
    def comparison(before: str, after: str, t=tenant):
        return compare(jobs.detail(t, before), jobs.detail(t, after))

    @r.delete("/assessments/{job}", status_code=204)
    def remove(job: str, t=tenant):
        jobs.delete(t, job)
        return Response(status_code=204)

    @r.get("/assessments/{job}/report")
    def export(job: str, format: Literal["json", "html", "csv"] = "json", t=tenant):
        data = jobs.export_data(t, job)
        try:
            body, mime = render(data, format)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
            raise jobs.JobError(
                500, "Report generation failed. Your assessment is saved. Retry export."
            ) from exc
        return Response(
            body,
            media_type=mime,
            headers={"Content-Disposition": f'attachment; filename="cognis-{job}.{format}"'},
        )

    return r
