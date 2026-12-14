"""Run the offline packaging check with python -I -m scripts.verify_install."""

import asyncio
import csv
import io
import json
import os
import tempfile
from importlib.metadata import version
from pathlib import Path
from unittest.mock import patch

import httpx


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


async def verify(client):
    async def get(path):
        return (await client.get(path)).raise_for_status()

    async def post(path, body):
        return (await client.post("/api/v1" + path, json=body)).raise_for_status().json()

    await get("/health/ready")
    require((await get("/api/v1/catalog")).json()["mode"] == "demo", "Demo mode required")
    require("dashboard.js" in (await get("/dashboard")).text, "Missing dashboard")
    for asset in [
        "dashboard.js",
        "dashboard.css",
        "ui.js",
        "assessments.js",
        "explore.js",
        "agent-check.js",
        "agent-view.js",
        "trace-input.js",
        "trace-review.js",
        "trace-view.js",
    ]:
        require((await get("/static/" + asset)).content, "Missing asset " + asset)
    parent = None
    measurements = {}
    for target in ("baseline", "improved"):
        create = "/assessments" if not parent else parent + "/retest"
        plan = await post(create, {"target": target})
        parent = "/assessments/" + plan["id"]
        await post(parent + "/approve", {})
        async with asyncio.timeout(15):
            while True:
                job = (await get("/api/v1" + parent)).json()
                if job["ended"]:
                    break
                await asyncio.sleep(0.05)
        require(job["state"] == "completed", "Incomplete " + target)
        report = "/api/v1" + parent + "/report?format="
        stored = (await get(report + "json")).json()
        summary = stored["summary"]
        require(summary == job["summary"], "Score summary mismatch")
        require(summary["conclusive"] == len(stored["checks"]) == 19, "Missing checks")
        require("Evidence ledger" in (await get(report + "html")).text, "Missing HTML ledger")
        rows = csv.DictReader(io.StringIO((await get(report + "csv")).text))
        require("evidence_id" in (rows.fieldnames or []), "Missing CSV columns")
        require(
            len(list(rows)) == len(stored["findings"]) == summary["counts"]["fail"],
            "Finding count mismatch",
        )
        measurements[target] = summary["score"]
    require(measurements == {"baseline": 50.6, "improved": 100}, "Unexpected fixture scores")
    require(stored["comparison"]["score_delta"] == 49.4, "Comparison mismatch")
    require((await get("/api/v1/modelmesh")).json()["live_calls"] == 0, "Expected no live attempts")
    return measurements


async def run():
    # Load the ASGI service only after isolating operator configuration.
    from app.main import app

    require(version("cognis-agent-evaluation") == app.version, "Version mismatch")
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://cognis.invalid",
            trust_env=False,
        ) as client,
    ):
        scores = await verify(client)
    return {"version": app.version, "scores": scores, "exports": ["json", "html", "csv"]}


def main():
    with tempfile.TemporaryDirectory(prefix="cognis-wheel-") as temp:
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(
                ("COGNIS_", "GROQ_", "GEMINI_", "CLOUDFLARE_", "NVIDIA_", "COHERE_")
            )
        }
        env.update(
            PYTHON_DOTENV_DISABLED="1",
            COGNIS_DATABASE_PATH=str(Path(temp) / "install.db"),
            COGNIS_MODE="demo",
            COGNIS_FREE_ONLY="true",
        )
        with patch.dict(os.environ, env, clear=True):
            print(json.dumps(asyncio.run(run())))


if __name__ == "__main__":
    main()
