"""Read at most 64 KiB before validation, including chunked requests."""

import json

from starlette.responses import JSONResponse


class RequestLimits:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH", "DELETE"}:
            await self.app(scope, receive, send)
            return
        body = bytearray()
        while True:
            part = await receive()
            if part["type"] == "http.disconnect":
                return
            if (
                len(body) + len(part.get("body", b""))
                > scope["app"].state.admission.policy.request_bytes
            ):
                await JSONResponse({"detail": "Request body too large"}, 413)(scope, receive, send)
                return
            body.extend(part.get("body", b""))
            if not part.get("more_body"):
                break
        if body:
            try:
                data = json.loads(body)
                stack = [(data, 0)]
                while stack:
                    value, depth = stack.pop()
                    if depth > 12 or (isinstance(value, (list, dict)) and len(value) > 128):
                        raise ValueError
                    if isinstance(value, dict):
                        stack.extend((v, depth + 1) for v in value.values())
                    elif isinstance(value, list):
                        stack.extend((v, depth + 1) for v in value)
            except (ValueError, RecursionError, UnicodeError):
                await JSONResponse({"detail": "Invalid or excessively nested JSON"}, 422)(
                    scope, receive, send
                )
                return
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)
