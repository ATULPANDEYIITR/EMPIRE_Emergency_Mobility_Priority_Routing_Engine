"""Local web application and JSON API for EMPIRE."""

from __future__ import annotations

import hmac
from dataclasses import replace
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import AppSettings
from .diagnostics import analyze_scenario
from .errors import code_for_status, error_payload
from .models import ScenarioValidationError
from .request_context import RequestIdMiddleware
from .reporting import plan_summary, plans_to_csv
from .rate_limit import SlidingWindowRateLimiter
from .scenario_transfer import ScenarioTransferError, export_scenario, import_scenario
from .scenario import engine_and_requests_from_dict
from .store import (
    IdempotencyConflictError,
    ScenarioRevisionConflictError,
    ScenarioStore,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
_ENV_UNSET = object()


class ScenarioSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    scenario: dict[str, Any]
    expected_revision: int | None = Field(default=None, ge=1)


def create_app(
    *,
    database_path: str | Path | None = None,
    api_token: str | None | object = _ENV_UNSET,
    allowed_hosts: list[str] | None = None,
    settings: AppSettings | None = None,
) -> FastAPI:
    """Create an application instance; arguments make tests isolated and repeatable."""
    selected_settings = settings or AppSettings.from_env()
    if database_path is not None:
        selected_settings = replace(selected_settings, database_path=Path(database_path))
    if api_token is not _ENV_UNSET:
        selected_settings = replace(selected_settings, api_token=api_token)
    if allowed_hosts is not None:
        selected_settings = replace(selected_settings, allowed_hosts=tuple(allowed_hosts))

    app = FastAPI(
        title="EMPIRE",
        description="Offline emergency mobility route-planning simulator API.",
        version="1.1.0",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = selected_settings
    app.state.store = ScenarioStore(selected_settings.database_path)
    app.state.api_token = selected_settings.api_token
    app.state.rate_limiter = SlidingWindowRateLimiter(
        selected_settings.rate_limit_requests,
        selected_settings.rate_limit_window_seconds,
    )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        detail = exc.detail if isinstance(exc.detail, str) else "The request could not be completed."
        payload = error_payload(
            code=code_for_status(exc.status_code),
            message=detail,
            request_id=getattr(request.state, "request_id", "unknown"),
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        issues = []
        for item in exc.errors():
            location = ".".join(str(part) for part in item.get("loc", ()))
            issues.append({
                "field": location,
                "code": "invalid_value",
                "message": "The supplied value is invalid.",
            })
        payload = error_payload(
            code="validation_failed",
            message="The request does not match the API schema.",
            request_id=getattr(request.state, "request_id", "unknown"),
        )
        payload["error"]["issues"] = issues
        return JSONResponse(status_code=422, content=payload)

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=list(selected_settings.allowed_hosts),
    )
    app.add_middleware(RequestIdMiddleware)

    @app.middleware("http")
    async def request_size_limit(request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH"} and request.url.path.startswith("/api/"):
            content_length = request.headers.get("content-length")
            if content_length is None:
                empty_action = request.method == "POST" and request.url.path.endswith(
                    ("/plan", "/plan.csv", "/diagnostics")
                )
                if not empty_action:
                    return JSONResponse(
                        status_code=411,
                        content=error_payload(
                            code="content_length_required",
                            message="Content-Length is required for API write requests.",
                            request_id=getattr(request.state, "request_id", "unknown"),
                        ),
                    )
            else:
                try:
                    body_size = int(content_length)
                except ValueError:
                    return JSONResponse(
                        status_code=400,
                        content=error_payload(
                            code="bad_request",
                            message="Invalid Content-Length header.",
                            request_id=getattr(request.state, "request_id", "unknown"),
                        )
                    )
                if body_size < 0:
                    return JSONResponse(
                        status_code=400,
                        content=error_payload(
                            code="bad_request",
                            message="Content-Length cannot be negative.",
                            request_id=getattr(request.state, "request_id", "unknown"),
                        ),
                    )
                if body_size > selected_settings.max_api_body_bytes:
                    return JSONResponse(
                        status_code=413,
                        content=error_payload(
                            code="payload_too_large",
                            message=f"API request body exceeds the {selected_settings.max_api_body_bytes // (1024 * 1024)} MiB limit.",
                            request_id=getattr(request.state, "request_id", "unknown"),
                        ),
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

    def require_api_rate_limit(request: Request) -> None:
        if selected_settings.rate_limit_requests == 0:
            return
        client_key = request.client.host if request.client is not None else "unknown"
        allowed, retry_after = app.state.rate_limiter.allow(client_key)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="Local API request quota exceeded. Retry after the indicated delay.",
                headers={"Retry-After": str(retry_after)},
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
        dependencies=[Depends(require_api_token), Depends(require_api_rate_limit)],
    )
    def list_scenarios(
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        q: str | None = Query(default=None, max_length=120),
    ) -> dict[str, Any]:
        items = app.state.store.list_scenarios(limit=limit, offset=offset, query=q)
        total = app.state.store.count_scenarios(q)
        return {
            "items": items,
            "count": total,
            "limit": limit,
            "offset": offset,
            "query": q,
        }

    @app.post(
        "/api/v1/scenarios",
        status_code=status.HTTP_201_CREATED,
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    def create_scenario(
        payload: ScenarioSubmission,
        request: Request,
        response: Response,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ) -> dict[str, Any]:
        _validate_scenario(payload.scenario)
        if idempotency_key is None:
            record = app.state.store.create_scenario(
                payload.name, payload.scenario, request_id=request.state.request_id
            )
            replayed = False
        else:
            try:
                record, replayed = app.state.store.create_scenario_idempotent(
                    payload.name,
                    payload.scenario,
                    idempotency_key,
                    request_id=request.state.request_id,
                )
            except IdempotencyConflictError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
        response.headers["ETag"] = f'"{record["revision"]}"'
        response.headers["Idempotency-Replayed"] = "true" if replayed else "false"
        return record

    @app.get(
        "/api/v1/scenarios/{scenario_id}",
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    def get_scenario(scenario_id: str, response: Response) -> dict[str, Any]:
        record = app.state.store.get_scenario(scenario_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Scenario not found.")
        response.headers["ETag"] = f'"{record["revision"]}"'
        return record

    @app.put(
        "/api/v1/scenarios/{scenario_id}",
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    def update_scenario(
        scenario_id: str,
        payload: ScenarioSubmission,
        request: Request,
        response: Response,
    ) -> dict[str, Any]:
        _validate_scenario(payload.scenario)
        try:
            record = app.state.store.update_scenario(
                scenario_id,
                payload.name,
                payload.scenario,
                expected_revision=payload.expected_revision,
                request_id=request.state.request_id,
            )
        except ScenarioRevisionConflictError as exc:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Scenario was changed by another update. "
                    f"Current revision is {exc.current_revision}; reload before saving."
                ),
            ) from exc
        if record is None:
            raise HTTPException(status_code=404, detail="Scenario not found.")
        response.headers["ETag"] = f'"{record["revision"]}"'
        return record

    @app.delete(
        "/api/v1/scenarios/{scenario_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    def delete_scenario(scenario_id: str, request: Request) -> None:
        if not app.state.store.delete_scenario(
            scenario_id, request_id=request.state.request_id
        ):
            raise HTTPException(status_code=404, detail="Scenario not found.")
        return None

    @app.post(
        "/api/v1/scenarios/{scenario_id}/plan",
        tags=["routing"],
        dependencies=[Depends(require_api_token)],
    )
    def plan_scenario(scenario_id: str, request: Request) -> dict[str, Any]:
        record = app.state.store.get_scenario(scenario_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Scenario not found.")
        engine, requests = _build_scenario(record["scenario"])
        plans = engine.plan_batch(requests)
        summary = {
            "total": len(plans),
            "planned": sum(plan.status == "planned" for plan in plans),
            "unroutable": sum(plan.status == "unroutable" for plan in plans),
        }
        app.state.store.record_audit_event(
            "route.planned",
            request.state.request_id,
            scenario_id=scenario_id,
            metadata={
                "route_count": summary["total"],
                "planned_count": summary["planned"],
                "unroutable_count": summary["unroutable"],
            },
        )
        return {
            "scenario_id": scenario_id,
            "scenario_name": record["name"],
            "live_traffic_used": False,
            "dispatch_executed": False,
            "plans": [plan.to_dict() for plan in plans],
            "summary": summary,
        }

    @app.post(
        "/api/v1/scenarios/{scenario_id}/plan.csv",
        tags=["routing"],
        dependencies=[Depends(require_api_token)],
    )
    def export_plan_csv(scenario_id: str, request: Request) -> Response:
        record = app.state.store.get_scenario(scenario_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Scenario not found.")
        engine, requests = _build_scenario(record["scenario"])
        plans = engine.plan_batch(requests)
        summary = plan_summary(plans)
        app.state.store.record_audit_event(
            "route.csv_exported",
            request.state.request_id,
            scenario_id=scenario_id,
            metadata={
                "route_count": summary["total"],
                "planned_count": summary["planned"],
                "unroutable_count": summary["unroutable"],
            },
        )
        return Response(
            content=plans_to_csv(plans),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="empire-routes-{record["id"]}.csv"'
            },
        )

    @app.post(
        "/api/v1/scenarios/{scenario_id}/diagnostics",
        tags=["routing"],
        dependencies=[Depends(require_api_token)],
    )
    def scenario_diagnostics(scenario_id: str, request: Request) -> dict[str, Any]:
        record = app.state.store.get_scenario(scenario_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Scenario not found.")
        result = analyze_scenario(record["scenario"])
        app.state.store.record_audit_event(
            "scenario.analyzed",
            request.state.request_id,
            scenario_id=scenario_id,
            metadata={
                "route_count": result["requests"]["total"],
                "planned_count": result["requests"]["planned"],
                "unroutable_count": result["requests"]["unroutable"],
            },
        )
        return {
            "scenario_id": scenario_id,
            "scenario_name": record["name"],
            **result,
        }

    @app.get(
        "/api/v1/scenarios/{scenario_id}/export",
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    def export_saved_scenario(scenario_id: str) -> Response:
        record = app.state.store.get_scenario(scenario_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Scenario not found.")
        try:
            content = export_scenario(record["name"], record["scenario"])
        except ScenarioTransferError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        filename = f"empire-scenario-{record['id']}.json"
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.post(
        "/api/v1/scenarios/import",
        status_code=status.HTTP_201_CREATED,
        tags=["scenarios"],
        dependencies=[Depends(require_api_token)],
    )
    async def import_saved_scenario(request: Request) -> dict[str, Any]:
        try:
            name, scenario = import_scenario(await request.body())
            _validate_scenario(scenario)
        except ScenarioTransferError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return app.state.store.create_scenario(
            name, scenario, request_id=request.state.request_id
        )

    @app.get(
        "/api/v1/audit",
        tags=["operations"],
        dependencies=[Depends(require_api_token)],
    )
    def list_audit_events(
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        scenario_id: str | None = Query(default=None, max_length=64),
    ) -> dict[str, Any]:
        items = app.state.store.list_audit_events(
            limit=limit, offset=offset, scenario_id=scenario_id
        )
        count = app.state.store.count_audit_events(scenario_id=scenario_id)
        return {
            "items": items,
            "count": count,
            "limit": limit,
            "offset": offset,
            "scenario_id": scenario_id,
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
