import time
import uuid
from pathlib import Path
from typing import Any

from alembic.script import ScriptDirectory
from alembic.util.exc import CommandError
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as SQLTimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from itam import activities, auth, community, discovery, participation
from itam.config import settings
from itam.db import SessionLocal
from itam.logging import configure_requests

logger = configure_requests()


class RequestBoundary:
    """Bound actual streamed bytes, including requests without Content-Length."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > 65536:
                response = JSONResponse(
                    status_code=413,
                    content={
                        "error": {"code": "body_too_large", "message": "Request exceeds 64 KiB"}
                    },
                )
                return await response(scope, receive, send)
            if not message.get("more_body", False):
                break
        sent = False

        async def replay() -> Message:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


def create_app() -> FastAPI:
    app = FastAPI(
        title="ITAM.BOT Backend",
        version="0.1.0",
        description=(
            "Community participation API. XP measures engagement, not knowledge. "
            "Bearer sessions are issued only after Telegram initData verification."
        ),
    )
    app.add_middleware(RequestBoundary)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
        )

    @app.middleware("http")
    async def request_metadata(request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        start = time.monotonic()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        route = request.scope.get("route")
        logger.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "route": getattr(route, "path", "unmatched"),
                "status": response.status_code,
                "duration_ms": round((time.monotonic() - start) * 1000, 2),
            },
        )
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        detail = exc.detail
        error = (
            detail if isinstance(detail, dict) else {"code": "http_error", "message": str(detail)}
        )
        headers = dict(exc.headers or {})
        if exc.status_code == 401:
            headers["WWW-Authenticate"] = "Bearer"
        if exc.status_code == 429:
            headers["Retry-After"] = "60"
        return JSONResponse(status_code=exc.status_code, content={"error": error}, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        fields = [
            {"field": ".".join(str(p) for p in error["loc"]), "message": error["msg"]}
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Invalid request",
                    "fields": fields,
                }
            },
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error(request: Request, exc: IntegrityError):
        # Never expose SQL, bind parameters, or database object names.
        return JSONResponse(
            status_code=409,
            content={
                "error": {
                    "code": "conflict",
                    "message": "Operation conflicts with current state",
                }
            },
        )

    @app.exception_handler(SQLTimeoutError)
    @app.exception_handler(OperationalError)
    async def database_unavailable(request: Request, exc: OperationalError):
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "database_unavailable",
                    "message": "Database temporarily unavailable",
                }
            },
        )

    @app.get("/health", tags=["Operations"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready", tags=["Operations"])
    def ready() -> dict[str, str]:
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
                revisions = set(db.scalars(text("SELECT version_num FROM alembic_version")).all())
                expected = set(
                    ScriptDirectory(
                        str(Path(__file__).resolve().parents[1] / "migrations")
                    ).get_heads()
                )
                if not expected or revisions != expected:
                    raise HTTPException(
                        503, detail={"code": "schema_not_ready", "message": "Run migrations"}
                    )
        except (SQLAlchemyError, CommandError, OSError):
            raise HTTPException(
                503,
                detail={"code": "schema_not_ready", "message": "Database or schema unavailable"},
            ) from None
        return {"status": "ready"}

    errors: dict[int | str, dict[str, Any]] = {
        status: {
            "description": description,
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "error": {
                                "type": "object",
                                "properties": {
                                    "code": {"type": "string"},
                                    "message": {"type": "string"},
                                },
                                "required": ["code", "message"],
                            }
                        },
                        "required": ["error"],
                    }
                }
            },
        }
        for status, description in [
            (401, "Invalid session"),
            (403, "Forbidden"),
            (404, "Not found"),
            (409, "State conflict"),
            (422, "Invalid request"),
            (429, "Rate limited"),
            (503, "Unavailable"),
        ]
    }
    for module in (auth, activities, participation, community, discovery):
        app.include_router(
            module.router,
            responses=errors,
            prefix="/api/v1" if module in (activities, participation) else "",
        )
    return app


app = create_app()
