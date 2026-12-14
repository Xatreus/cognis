"""Explicitly saved, unverified review counts. No user text, paths or event payloads."""

import json
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.assessment.jobs import JobError
from app.assessment.results import now
from app.storage.database import transaction

Count = Annotated[int, Field(ge=0, le=2000)]
QUICK = {f"ASI{i:02}" for i in range(1, 11)} | {"Privacy"}
POLICY = {
    "Tool permissions",
    "Prior approval",
    "Workspace boundary",
    "Sensitive data",
    "Call budget",
}


class Counts(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    observed: Count
    flagged: Count
    unknown: Count = 0


class Run(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    runs: int = Field(ge=0, le=100)
    calls: Count
    controls: dict[str, Counts]


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["recording", "policy", "inventory"]
    current: Run
    previous: Run | None = None
    inventory: dict[str, Annotated[int, Field(ge=0, le=50000)]] | None = None
    incomplete: bool = False

    @model_validator(mode="after")
    def validate_counts(self):
        if self.inventory is not None:
            if set(self.inventory) != {"source", "tests", "manifests", "locks"}:
                raise ValueError("Invalid inventory")
            if self.inventory["tests"] > self.inventory["source"]:
                raise ValueError("Invalid test count")
        if self.kind == "inventory" and (
            self.inventory is None or self.current.runs or self.current.calls
        ):
            raise ValueError("Invalid inventory report")
        if self.previous is not None and self.kind != "policy":
            raise ValueError("Only a policy comparison can include two runs")
        for run in (self.current, self.previous):
            if run is None:
                continue
            if self.kind != "inventory" and not 1 <= run.runs <= run.calls <= run.runs * 500:
                raise ValueError("Invalid run count")
            keys = set(run.controls)
            if self.kind == "policy":
                if run.runs != 1 or keys not in (POLICY, POLICY | {"Expected sequence"}):
                    raise ValueError("Invalid policy controls")
                if keys != set(self.current.controls):
                    raise ValueError("Mismatched policies")
            elif keys != QUICK:
                raise ValueError("Invalid recording controls")
            for name, c in run.controls.items():
                limit = 500 if name == "Expected sequence" else run.calls
                if c.flagged > c.observed or c.observed + c.unknown > limit:
                    raise ValueError("Inconsistent control counts")
        return self


def routes(auth):
    router = APIRouter(prefix="/api/v1/reviews")
    tenant = Depends(auth)

    @router.post("", status_code=201)
    def store(review: Review, t=tenant):
        key, stamp = str(uuid4()), now()
        with transaction(write=True) as db:
            count = db.execute(
                "SELECT COUNT(*) AS n FROM saved_reviews WHERE tenant=?", (t,)
            ).fetchone()
            if count["n"] >= 500:
                raise JobError(409, "Workspace review limit reached. Remove an old saved review.")
            db.execute(
                "INSERT INTO saved_reviews(id,tenant,created,report) VALUES (?,?,?,?)",
                (key, t, stamp, review.model_dump_json()),
            )
        return {"id": key, "created": stamp}

    @router.get("")
    def reviews(t=tenant, offset: int = Query(0, ge=0), limit: int = Query(15, ge=1, le=50)):
        with transaction() as db:
            total = db.execute(
                "SELECT COUNT(*) AS n FROM saved_reviews WHERE tenant=?", (t,)
            ).fetchone()["n"]
            rows = db.execute(
                "SELECT id,created,report FROM saved_reviews WHERE tenant=? ORDER BY created DESC,id DESC LIMIT ? OFFSET ?",
                (t, limit, offset),
            )
            items = [
                {
                    "id": r["id"],
                    "created": r["created"],
                    "source": "unverified_review",
                    "report": json.loads(r["report"]),
                }
                for r in rows
            ]
            return {
                "items": items,
                "total": total,
                "backend": "PostgreSQL" if db.postgres else "SQLite",
            }

    @router.delete("/{key}", status_code=204)
    def remove(key: str, t=tenant):
        with transaction(write=True) as db:
            if not db.execute(
                "DELETE FROM saved_reviews WHERE id=? AND tenant=?", (key, t)
            ).rowcount:
                raise JobError(404, "Saved review not found")
        return Response(status_code=204)

    return router
