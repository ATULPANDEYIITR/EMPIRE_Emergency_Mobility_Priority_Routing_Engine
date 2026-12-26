"""Stable public error contracts for the EMPIRE API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class FieldIssue:
    """A safe, client-displayable input issue."""

    field: str
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"field": self.field, "code": self.code, "message": self.message}


@dataclass(frozen=True, slots=True)
class APIError:
    """Expected application error with a stable HTTP status and machine code."""

    status_code: int
    code: str
    message: str

    def __post_init__(self) -> None:
        if not 400 <= self.status_code <= 599:
            raise ValueError("API errors must use a 4xx or 5xx status")
        if not self.code or not self.code.replace("_", "").isalnum():
            raise ValueError("API error code must be a non-empty identifier")
        if not self.message.strip():
            raise ValueError("API error message must not be empty")


def error_payload(
    *,
    code: str,
    message: str,
    request_id: str,
    issues: list[FieldIssue] | None = None,
) -> dict[str, Any]:
    """Build the stable error envelope; never include exception internals."""
    error: dict[str, Any] = {
        "code": code,
        "message": message,
        "request_id": request_id,
    }
    if issues:
        error["issues"] = [issue.to_dict() for issue in issues]
    return {"error": error}


def code_for_status(status_code: int) -> str:
    """Return the default public error code for common HTTP failures."""
    return {
        400: "bad_request",
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        405: "method_not_allowed",
        409: "conflict",
        411: "content_length_required",
        413: "payload_too_large",
        422: "validation_failed",
        429: "rate_limited",
        500: "internal_error",
        503: "service_unavailable",
    }.get(status_code, "request_failed")
