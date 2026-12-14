"""Cognis HTTP API.

Do not expose this service publicly without authentication, durable storage,
tenant isolation, quotas, and isolated workers for untrusted target agents.
"""

import logging
import os
import secrets
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

load_dotenv()

from app.config import VERSION, mode, policy
from app.engine.evaluator import run_demo_evaluation
from app.observability.logging import configure_logging, event
from app.schemas.evaluations import EvaluationRequest, EvaluationResponse
from app.security.admission import Admission, Guard
from app.storage.evaluations import (
    check_store,
    get_evaluation,
    initialize_store,
    list_evaluations,
    save_evaluation,
)

configure_logging()
logger = logging.getLogger(__name__)

COGNIS_ENV = os.getenv("COGNIS_ENV", "development").strip().lower()

from app.security.auth_config import unique_mapping, validate_production_auth_config

try:
    validate_production_auth_config(os.environ)
except ValueError as exc:
    raise RuntimeError(f"Invalid production authentication configuration: {exc}") from exc


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = policy()
    app.state.admission = Admission(settings)
    await run_in_threadpool(initialize_store)
    event("startup")
    import httpx

    from app.assessment.jobs import Worker

    app.state.provider_client = httpx.AsyncClient(
        trust_env=False, follow_redirects=False, timeout=3
    )
    workers = [Worker(settings.retention_days if i == 0 else 0) for i in range(settings.workers)]
    app.state.workers = workers
    for worker in workers:
        worker.thread.start()
    try:
        yield
    finally:
        for worker in workers:
            worker.stop.set()
        for worker in workers:
            await run_in_threadpool(worker.close)
        app.state.workers = []
        await app.state.provider_client.aclose()
    event("shutdown")


def persist_evaluation(result: EvaluationResponse, tenant_id: str) -> EvaluationResponse:
    """Persist a completed result before returning it to the caller."""
    try:
        save_evaluation(result, tenant_id=tenant_id)
    except Exception as exc:
        logger.error("Could not persist evaluation result (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=503, detail="Evaluation completed but could not be stored"
        ) from exc
    return result


app = FastAPI(
    title="Cognis Agent Security Assessment API",
    description=("Run reviewed deterministic checks against isolated synthetic agents."),
    docs_url=None,
    redoc_url=None,
    version=VERSION,
    lifespan=lifespan,
)


@app.middleware("http")
async def security_headers(request, call_next):
    """Set conservative browser-facing headers for static and API responses."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
    )
    return response


async def require_api_key(authorization: str | None = Header(default=None)) -> str:
    """Authenticate a bearer token and return its server-configured tenant identity."""
    import json

    configured: dict[str, str] = {}
    raw_map = os.getenv("COGNIS_API_KEYS_JSON", "").strip()
    if raw_map:
        try:
            parsed = json.loads(raw_map, object_pairs_hook=unique_mapping)
            if (
                not isinstance(parsed, dict)
                or not parsed
                or not all(
                    isinstance(k, str) and k.strip() == k and k and isinstance(v, str) and v.strip()
                    for k, v in parsed.items()
                )
            ):
                raise ValueError("Expected a JSON object mapping API keys to tenant IDs")
            configured.update({k: v.strip() for k, v in parsed.items()})
        except (json.JSONDecodeError, ValueError) as exc:
            raise HTTPException(
                status_code=503, detail="API key tenant mapping is invalid"
            ) from exc
    legacy_key = os.getenv("COGNIS_API_KEY", "").strip()
    if legacy_key in configured:
        raise HTTPException(status_code=503, detail="Ambiguous workspace authentication")
    if legacy_key:
        configured.setdefault(
            legacy_key, os.getenv("COGNIS_TENANT_ID", "default").strip() or "default"
        )
    if not configured:
        if COGNIS_ENV == "production" or app.state.admission.policy.production:
            raise HTTPException(status_code=503, detail="API authentication is not configured")
        return "local"
    scheme, _, supplied = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not supplied:
        raise HTTPException(status_code=401, detail="Valid bearer token required")
    matched_tenant = None
    for token, candidate_tenant in configured.items():
        if secrets.compare_digest(supplied.encode(), token.encode()):
            matched_tenant = candidate_tenant
    if matched_tenant is None:
        raise HTTPException(status_code=401, detail="Valid bearer token required")
    return matched_tenant


@app.get("/health/live", tags=["health"])
def liveness():
    return {"status": "alive"}


@app.get("/health/ready", tags=["health"])
def readiness():
    """Report ready only when the configured persistence backend responds."""
    try:
        check_store()
    except Exception as exc:
        event("database_unavailable", error=type(exc).__name__)
        raise HTTPException(status_code=503, detail="Persistence backend is not ready") from exc
    if not all(worker.healthy() for worker in app.state.workers):
        raise HTTPException(status_code=503, detail="Assessment worker is not ready")
    return {"status": "ready"}


@app.get("/health/components", tags=["health"])
def components(tenant: str = Depends(require_api_key)):
    from app.inference.providers import settings

    try:
        check_store()
        database = "available"
    except (sqlite3.Error, psycopg.Error, OSError, RuntimeError, ValueError):
        database = "unavailable"
    workers = app.state.workers
    attempts = {}
    if database == "available":
        from app.inference.telemetry import snapshot

        attempts = {r["name"]: r["last_status"] for r in snapshot(tenant, "live")["providers"]}
    return {
        "database": database,
        "workers_ready": sum(w.healthy() for w in workers),
        "workers_expected": app.state.admission.policy.workers,
        "inference_required": False,
        "mode": mode(),
        "eligible_contracts": sum(p["eligible"] for p in settings()),
        "last_live_status": attempts,
        "inference_status": "unmeasured" if not attempts else "recorded",
    }


@app.get("/health", tags=["health"], include_in_schema=False)
def health_check():
    return {"status": "ok"}


@app.post("/evaluations", response_model=EvaluationResponse, tags=["evaluations"])
def create_evaluation(request: EvaluationRequest, tenant_id: str = Depends(require_api_key)):
    try:
        return persist_evaluation(
            run_demo_evaluation(include_traces=request.include_traces), tenant_id
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Demo evaluation execution failed (%s)", type(exc).__name__)
        raise HTTPException(status_code=500, detail="Evaluation execution failed") from exc


@app.get(
    "/evaluations/history",
    tags=["evaluations"],
    summary="List persisted evaluation runs",
)
def evaluation_history(limit: int = 20, offset: int = 0, tenant_id: str = Depends(require_api_key)):
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(
            status_code=422, detail="limit must be 1..100 and offset must be non-negative"
        )
    return list_evaluations(limit=limit, offset=offset, tenant_id=tenant_id)


@app.get(
    "/evaluations/history/{evaluation_id}",
    tags=["evaluations"],
    summary="Retrieve a persisted evaluation run",
)
def evaluation_history_detail(evaluation_id: str, tenant_id: str = Depends(require_api_key)):
    record = get_evaluation(evaluation_id, tenant_id=tenant_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    return record


_STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")


@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
def dashboard():
    """Serve the browser-based evaluation console."""
    return HTMLResponse((_STATIC_DIR / "dashboard.html").read_text(encoding="utf-8"))


@app.get("/", include_in_schema=False)
def root():
    return JSONResponse(
        {
            "service": "Cognis",
            "dashboard": "/dashboard",
            "schema": "/openapi.json",
            "health": "/health/ready",
        }
    )


from app.assessment.jobs import JobError
from app.assessment.routes import routes


@app.exception_handler(sqlite3.OperationalError)
@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(psycopg.errors.UndefinedTable)
@app.exception_handler(psycopg.errors.InsufficientPrivilege)
async def storage_outage(request, exc):
    event("storage_failure", error=type(exc).__name__)
    return JSONResponse({"detail": "Persistence backend unavailable"}, status_code=503)


@app.exception_handler(JobError)
async def job_error(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


from app.assessment.saved import routes as saved_routes

app.include_router(routes(require_api_key))
app.include_router(saved_routes(require_api_key))

from app.inference.routes import routes as inference_routes

app.include_router(inference_routes(require_api_key))

from fastapi.exceptions import RequestValidationError

from app.security.limits import RequestLimits

app.state.admission = Admission(policy())
app.state.workers = []
app.add_middleware(RequestLimits)
app.add_middleware(Guard)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse({"detail": "Invalid request fields"}, status_code=422)


from app.threat_intel.routes import router as inventory_router

app.include_router(inventory_router, dependencies=[Depends(require_api_key)])
