"""Validated runtime policy. Read during startup after dotenv initialization."""

import os
from dataclasses import dataclass
from urllib.parse import urlsplit

from app.security.auth_config import validate_production_auth_config

VERSION = "0.5.0"


def mode() -> str:
    value = os.getenv("COGNIS_MODE", "demo").strip().lower()
    if value not in {"demo", "free_ai"}:
        raise ValueError("COGNIS_MODE must be demo or free_ai")
    if os.getenv("COGNIS_FREE_ONLY", "true").lower() != "true":
        raise ValueError("Cognis requires COGNIS_FREE_ONLY=true")
    return value


def number(name, default, low, high):
    raw = os.getenv("COGNIS_" + name, str(default))
    if not raw.isdecimal() or len(raw) > 8 or not low <= int(raw) <= high:
        raise ValueError(f"COGNIS_{name} must be in {low}..{high}")
    return int(raw)


@dataclass(frozen=True)
class Policy:
    production: bool
    origins: tuple[str, ...]
    request_bytes: int
    requests_per_minute: int
    concurrency: int
    workers: int
    tenant_concurrency: int
    deadline: int
    retention_days: int


def policy():
    env = os.getenv("COGNIS_ENV", "development").lower().strip()
    if env not in {"development", "production"}:
        raise ValueError("COGNIS_ENV must be development or production")
    production = env == "production"
    mode()
    validate_production_auth_config(os.environ)
    db = os.getenv("COGNIS_DATABASE_URL", "").strip()
    path = os.getenv("COGNIS_DATABASE_PATH", "").strip()
    if db and not db.startswith(("postgres://", "postgresql://")):
        raise ValueError("Use a PostgreSQL database URL")
    if not db and (path == ":memory:" or (production and not path)):
        raise ValueError("Configure persistent database storage")
    origins = tuple(
        s.strip() for s in os.getenv("COGNIS_ALLOWED_ORIGINS", "").split(",") if s.strip()
    )
    if production and not origins:
        raise ValueError("Production requires explicit HTTPS origins")
    for origin in origins:
        parts = urlsplit(origin)
        if (
            parts.scheme not in ({"https"} if production else {"http", "https"})
            or not parts.hostname
            or parts.username is not None
            or "*" in origin
            or origin != f"{parts.scheme}://{parts.netloc}"
            or parts.port == 0
            or any(c.isspace() for c in origin)
        ):
            raise ValueError("Invalid COGNIS_ALLOWED_ORIGINS entry")
    if os.getenv("COGNIS_LOG_LEVEL", "INFO").upper() not in {
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    }:
        raise ValueError("Invalid COGNIS_LOG_LEVEL")
    return Policy(
        production,
        origins,
        number("MAX_REQUEST_BYTES", 65536, 1024, 65536),
        number("REQUESTS_PER_MINUTE", 600, 1, 10000),
        number("HTTP_CONCURRENCY", 32, 1, 128),
        number("JOB_WORKERS", 1, 1, 4),
        number("TENANT_CONCURRENCY", 2, 1, 8),
        number("JOB_DEADLINE_SECONDS", 60, 5, 300),
        number("RETENTION_DAYS", 0, 0, 3650),
    )


def provider_enabled(name):
    enabled = os.getenv("COGNIS_ENABLED_PROVIDERS", "").split(",")
    return name in {"groq", "cloudflare", "nvidia", "cohere"} and name in {
        n.strip() for n in enabled
    }
