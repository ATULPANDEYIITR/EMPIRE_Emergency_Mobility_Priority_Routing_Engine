"""Request correlation identifiers for the EMPIRE HTTP application."""

from __future__ import annotations

import re
import secrets
from typing import Any, Awaitable, Callable

_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")


def resolve_request_id(candidate: str | None) -> str:
    """Keep safe bounded client IDs; replace missing or malformed values."""
    if candidate is not None and _REQUEST_ID_PATTERN.fullmatch(candidate):
        return candidate
    return secrets.token_hex(16)


class RequestIdMiddleware:
    """ASGI middleware that stores and returns a safe request correlation ID."""

    def __init__(self, app: Callable[..., Awaitable[Any]]) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        raw = headers.get(b"x-request-id")
        try:
            candidate = raw.decode("ascii") if raw is not None else None
        except UnicodeDecodeError:
            candidate = None
        request_id = resolve_request_id(candidate)
        scope.setdefault("state", {})["request_id"] = request_id

        async def send_with_request_id(message) -> None:
            if message["type"] == "http.response.start":
                response_headers = list(message.get("headers", []))
                response_headers.append((b"x-request-id", request_id.encode("ascii")))
                message["headers"] = response_headers
            await send(message)

        await self.app(scope, receive, send_with_request_id)
