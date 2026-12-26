"""Local web application and JSON API for EMPIRE."""

from __future__ import annotations

import hmac
import os
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .models import ScenarioValidationError
from .request_context import RequestIdMiddleware
from .scenario import engine_and_requests_from_dict
from .store import ScenarioStore

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_API_BODY_BYTES = 6 * 1024 * 1024
_ENV_UNSET = object()


class ScenarioSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    scenario: dict[str, Any]


def _allowed_hosts(value: str | None) -> list[str]:
    if value is None:
        return ["localhost", "127.0.0.1"]
    hosts = [host.strip() for host in value.split(",") if host.strip()]
    return hosts or ["localhost", "127.0.0.1"]


def create_app(
    *,
    database_path: str | Path | None = None,
    api_token: str | None | object = _ENV_UNSET,
    allowed_hosts: list[str] | None = None,
) -> FastAPI:
    """Create an application instance; arguments make tests isolated and repeatable."""
    selected_path = database_path or os.getenv("EMPIRE_DB_PATH", "./data/empire.sqlite3")
    selected_token = os.getenv("EMPIRE_API_TOKEN") if api_token is _ENV_UNSET else api_token
    if selected_token == "":
        selected_token = None
    if selected_token is not None and (
        not isinstance(selected_token, str) or len(selected_token) < 32
    ):
        raise ValueError("EMPIRE_API_TOKEN must contain at least 32 characters when configured")

    app = FastAPI(
        title="EMPIRE",
        description="Offline emergency mobility route-planning simulator API.",
        version="1.1.0",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.store = ScenarioStore(selected_path)
    app.state.api_token = selected_token

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=allowed_hosts or _allowed_hosts(os.getenv("EMPIRE_ALLOWED_HOSTS")),
    )

    @app.middleware("http")
    async def request_size_limit(request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH"} and request.url.path.startswith("/api/"):
            content_length = request.headers.get("content-length")
            if content_length is None:
                empty_plan = request.method == "POST" and request.url.path.endswith("/plan")
                if not empty_plan:
                    return JSONResponse(
                        status_code=411,
                        content={"detail": "Content-Length is required for API write requests."},
                    )
            else:
                try:
                    body_size = int(content_length)
                except ValueError:
                    return JSONResponse(
                        status_code=400, content={"detail": "Invalid Content-Length header."}
                    )
                if body_size < 0:
                    return JSONResponse(
                        status_code=400,
                        content={"detail": "Content-Length cannot be negative."},
                    )
                if body_size > MAX_API_BODY_BYTES:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": "API request body exceeds the 6 MiB limit."},
                    )
        return await call_next(request)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def require_api_token(
        request: Request,
        authorization: str | None = Header(default=None),
    ) -> None:
        expected = request.app.state.api_token
        if expected is None:
            return
        supplied = authorization or ""
        if not hmac.compare_digest(supplied.encode("utf-8"), f"Bearer {expected}".encode("utf-8")):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="A valid bearer token is required.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/v1/healthz", tags=["operations"])
    def liveness() -> dict[str, str]:
        return {"status": "ok", "service": "empire"}

    @app.get("/api/v1/readyz", tags=["operations"])
    def readiness() -> dict[str, str]:
        try:
            app.state.store.ping()
        except Exception as exc:  # pragma: no cover - exercised by deployment monitoring
            raise HTTPException(status_code=503, detail="Scenario database is unavailable.") from exc
        return {"status": "ready", "database": "ok"}

    @app.get(
        "/api/v1/scenarios",
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    def list_scenarios() -> dict[str, Any]:
        items = app.state.store.list_scenarios()
        return {"items": items, "count": len(items)}

    @app.post(
        "/api/v1/scenarios",
        status_code=status.HTTP_201_CREATED,
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    def create_scenario(payload: ScenarioSubmission) -> dict[str, Any]:
        _validate_scenario(payload.scenario)
        return app.state.store.create_scenario(payload.name, payload.scenario)

    @app.get(
        "/api/v1/scenarios/{scenario_id}",
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    def get_scenario(scenario_id: str) -> dict[str, Any]:
        record = app.state.store.get_scenario(scenario_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Scenario not found.")
        return record

    @app.put(
        "/api/v1/scenarios/{scenario_id}",
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    def update_scenario(scenario_id: str, payload: ScenarioSubmission) -> dict[str, Any]:
        _validate_scenario(payload.scenario)
        record = app.state.store.update_scenario(
            scenario_id, payload.name, payload.scenario
        )
        if record is None:
            raise HTTPException(status_code=404, detail="Scenario not found.")
        return record

    @app.delete(
        "/api/v1/scenarios/{scenario_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    def delete_scenario(scenario_id: str) -> None:
        if not app.state.store.delete_scenario(scenario_id):
            raise HTTPException(status_code=404, detail="Scenario not found.")
        return None

    @app.post(
        "/api/v1/scenarios/{scenario_id}/plan",
        tags=["routing"],
        dependencies=[Depends(require_api_token)],
    )
    def plan_scenario(scenario_id: str) -> dict[str, Any]:
        record = app.state.store.get_scenario(scenario_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Scenario not found.")
        engine, requests = _build_scenario(record["scenario"])
        plans = engine.plan_batch(requests)
        return {
            "scenario_id": scenario_id,
            "scenario_name": record["name"],
            "live_traffic_used": False,
            "dispatch_executed": False,
            "plans": [plan.to_dict() for plan in plans],
            "summary": {
                "total": len(plans),
                "planned": sum(plan.status == "planned" for plan in plans),
                "unroutable": sum(plan.status == "unroutable" for plan in plans),
            },
        }

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


def _build_scenario(data: dict[str, Any]):
    try:
        return engine_and_requests_from_dict(data)
    except ScenarioValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _validate_scenario(data: dict[str, Any]) -> None:
    _build_scenario(data)


app = create_app()
