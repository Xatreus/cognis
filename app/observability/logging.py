"""Log operational metadata only. Never emit user input, credentials or HTTP query strings."""

import json
import logging
import os
from datetime import UTC, datetime

logger = logging.getLogger("cognis.events")


def configure_logging() -> None:
    level = os.getenv("COGNIS_LOG_LEVEL", "INFO").upper()
    logging.basicConfig(level=level, format="%(message)s")
    logger.setLevel(level)
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)


def event(kind, **fields):
    allowed = {
        "request_id",
        "assessment_id",
        "route",
        "duration_ms",
        "status",
        "provider",
        "source",
        "error",
        "state",
        "count",
    }
    record = {"time": datetime.now(UTC).isoformat(), "event": kind}
    record.update({k: v for k, v in fields.items() if k in allowed})
    logger.log(
        logging.WARNING if "error" in fields else logging.INFO,
        json.dumps(record, separators=(",", ":")),
    )
