"""Process-local HTTP admission limits and origin checks. No cookies or proxy headers."""

import re
import time
from collections import Counter
from threading import Lock
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse, Response

from app.observability.logging import event


class Admission:
    def __init__(self, policy):
        self.policy = policy
        self.lock = Lock()
        self.counts = Counter()
        self.window = 0
        self.active = 0

    def enter(self, peer):
        with self.lock:
            window = int(time.monotonic() // 60)
            if window != self.window:
                self.window = window
                self.counts.clear()
            if peer not in self.counts and len(self.counts) >= 4096:
                return False
            self.counts[peer] += 1
            if (
                self.counts[peer] > self.policy.requests_per_minute
                or self.active >= self.policy.concurrency
            ):
                return False
            self.active += 1
            return True

    def leave(self):
        with self.lock:
            self.active -= 1


class Guard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        guard = scope["app"].state.admission
        policy = guard.policy
        started = time.monotonic()
        request_id = uuid4().hex
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        host = headers.get("host", "").lower()
        local = bool(
            re.fullmatch(
                r"(?:localhost|127[.]0[.]0[.]1|testserver|cognis[.]invalid|\[::1\])(?::[0-9]{1,5})?",
                host,
            )
        )
        allowed = origin in policy.origins or (
            not policy.production and local and origin == scope["scheme"] + "://" + host
        )
        status = None

        async def reply(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                out = MutableHeaders(scope=message)
                out["X-Request-ID"] = request_id
                out["Cache-Control"] = "no-store"
                out["X-Content-Type-Options"] = "nosniff"
                if origin and allowed:
                    out["Access-Control-Allow-Origin"] = origin
                    out.add_vary_header("Origin")
                    out["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
                    out["Access-Control-Allow-Headers"] = (
                        "Authorization, Content-Type, Last-Event-ID"
                    )
            await send(message)

        entered = False
        try:
            if (origin is not None and not allowed) or len(headers.getlist("origin")) > 1:
                return await JSONResponse({"detail": "Origin not allowed"}, 403)(
                    scope, receive, reply
                )
            if not policy.production and not local and not os_auth_configured():
                return await JSONResponse({"detail": "Local demo requires a loopback host"}, 403)(
                    scope, receive, reply
                )
            if scope["method"] == "OPTIONS" and origin:
                return await Response(status_code=204)(scope, receive, reply)
            if scope["path"] not in {"/health", "/health/live", "/health/ready"}:
                entered = guard.enter((scope.get("client") or ("unknown",))[0])
                if not entered:
                    return await JSONResponse(
                        {"detail": "Request limit reached. Retry later."},
                        429,
                        headers={"Retry-After": "60"},
                    )(scope, receive, reply)
            await self.app(scope, receive, reply)
        except Exception as exc:
            event("request_error", request_id=request_id, error=type(exc).__name__)
            if status is not None:
                raise
            await JSONResponse(
                {"detail": "Request failed. Check the request ID in server logs."}, 500
            )(scope, receive, reply)
        finally:
            if entered:
                guard.leave()
            route = getattr(scope.get("route"), "path", "unmatched")
            event(
                "request",
                request_id=request_id,
                route=route,
                status=status or 500,
                duration_ms=round((time.monotonic() - started) * 1000, 2),
            )


def os_auth_configured():
    import os

    return bool(
        os.getenv("COGNIS_API_KEY", "").strip() or os.getenv("COGNIS_API_KEYS_JSON", "").strip()
    )
