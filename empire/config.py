"""Validated runtime configuration for the optional EMPIRE web application."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

DEFAULT_ALLOWED_HOSTS = ("localhost", "127.0.0.1")
DEFAULT_MAX_API_BODY_BYTES = 6 * 1024 * 1024
DEFAULT_RATE_LIMIT_REQUESTS = 0
DEFAULT_RATE_LIMIT_WINDOW_SECONDS = 60


def _parse_hosts(raw: str | None) -> tuple[str, ...]:
    if raw is None or not raw.strip():
        return DEFAULT_ALLOWED_HOSTS
    hosts = tuple(dict.fromkeys(part.strip().lower() for part in raw.split(",") if part.strip()))
    if not hosts:
        return DEFAULT_ALLOWED_HOSTS
    invalid = [host for host in hosts if any(ch.isspace() for ch in host)]
    if invalid:
        raise ValueError("EMPIRE_ALLOWED_HOSTS contains whitespace inside a host name")
    return hosts


@dataclass(frozen=True, slots=True)
class AppSettings:
    """Immutable, validated settings; secrets are intentionally excluded from repr."""

    database_path: Path
    api_token: str | None = field(repr=False)
    allowed_hosts: tuple[str, ...]
    max_api_body_bytes: int = DEFAULT_MAX_API_BODY_BYTES
    rate_limit_requests: int = DEFAULT_RATE_LIMIT_REQUESTS
    rate_limit_window_seconds: int = DEFAULT_RATE_LIMIT_WINDOW_SECONDS

    def __post_init__(self) -> None:
        path = Path(self.database_path).expanduser()
        if not str(path).strip():
            raise ValueError("EMPIRE_DB_PATH must not be empty")
        object.__setattr__(self, "database_path", path)
        if self.api_token == "":
            object.__setattr__(self, "api_token", None)
        if self.api_token is not None and len(self.api_token) < 32:
            raise ValueError("EMPIRE_API_TOKEN must contain at least 32 characters")
        if not self.allowed_hosts:
            raise ValueError("at least one allowed host must be configured")
        if self.max_api_body_bytes < 1024:
            raise ValueError("max_api_body_bytes must be at least 1024 bytes")
        if (
            isinstance(self.rate_limit_requests, bool)
            or not isinstance(self.rate_limit_requests, int)
            or not 0 <= self.rate_limit_requests <= 100_000
        ):
            raise ValueError("rate_limit_requests must be an integer from 0 to 100000")
        if (
            isinstance(self.rate_limit_window_seconds, bool)
            or not isinstance(self.rate_limit_window_seconds, int)
            or not 1 <= self.rate_limit_window_seconds <= 3600
        ):
            raise ValueError("rate_limit_window_seconds must be an integer from 1 to 3600")

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "AppSettings":
        """Read configuration from an explicit mapping or the process environment."""
        source = os.environ if environ is None else environ
        raw_path = source.get("EMPIRE_DB_PATH", "./data/empire.sqlite3")
        if not raw_path.strip():
            raise ValueError("EMPIRE_DB_PATH must not be empty")
        token = source.get("EMPIRE_API_TOKEN") or None
        return cls(
            database_path=Path(raw_path),
            api_token=token,
            allowed_hosts=_parse_hosts(source.get("EMPIRE_ALLOWED_HOSTS")),
            rate_limit_requests=int(source.get("EMPIRE_RATE_LIMIT_REQUESTS", DEFAULT_RATE_LIMIT_REQUESTS)),
            rate_limit_window_seconds=int(
                source.get("EMPIRE_RATE_LIMIT_WINDOW_SECONDS", DEFAULT_RATE_LIMIT_WINDOW_SECONDS)
            ),
        )
