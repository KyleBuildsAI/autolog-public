"""
autolog.middleware - HTTP middleware for FastAPI and Flask.

Automatically logs every request with method, path, status code, duration,
and an auto-generated request ID.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Optional

import structlog


# ---------------------------------------------------------------------------
# FastAPI / Starlette Middleware
# ---------------------------------------------------------------------------


class FastAPIMiddleware:
    """
    ASGI middleware for FastAPI / Starlette that logs every HTTP request.

    Logs include: method, path, status_code, duration_seconds, request_id.
    A unique request_id is generated per request and bound to the structlog
    context so all logs within the request handler also carry it.

    Usage::

        from fastapi import FastAPI
        from autolog import FastAPIMiddleware, configure

        app = FastAPI()
        app.add_middleware(FastAPIMiddleware)

    Args:
        app: The ASGI application.
        header_name: Response header for the request ID (default: X-Request-ID).
        log_level: Log level for successful requests (default: "info").
    """

    def __init__(
        self,
        app: Any,
        header_name: str = "X-Request-ID",
        log_level: str = "info",
    ) -> None:
        self.app = app
        self.header_name = header_name
        self.log_level = log_level
        self.logger = structlog.get_logger("autolog.middleware")

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        method = scope.get("method", "WEBSOCKET")
        path = scope.get("path", "/")
        query = scope.get("query_string", b"").decode("utf-8", errors="replace")

        # Bind request_id to context for downstream loggers
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        status_code: Optional[int] = None

        async def send_wrapper(message: dict) -> None:
            nonlocal status_code
            if message.get("type") == "http.response.start":
                status_code = message.get("status")
                # Inject request ID into response headers
                headers = list(message.get("headers", []))
                headers.append(
                    (self.header_name.lower().encode(), request_id.encode())
                )
                message = {**message, "headers": headers}
            await send(message)

        start = time.perf_counter()
        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:
            duration = time.perf_counter() - start
            self.logger.error(
                "http_request",
                method=method,
                path=path,
                query=query if query else None,
                status_code=500,
                duration_seconds=round(duration, 4),
                request_id=request_id,
                exception_type=type(exc).__name__,
                exception_message=str(exc),
            )
            raise
        else:
            duration = time.perf_counter() - start
            log_data: dict[str, Any] = {
                "method": method,
                "path": path,
                "status_code": status_code,
                "duration_seconds": round(duration, 4),
                "request_id": request_id,
            }
            if query:
                log_data["query"] = query

            level = self.log_level
            if status_code and status_code >= 500:
                level = "error"
            elif status_code and status_code >= 400:
                level = "warning"

            getattr(self.logger, level)("http_request", **log_data)
        finally:
            structlog.contextvars.unbind_contextvars("request_id")


# ---------------------------------------------------------------------------
# Flask / WSGI Middleware
# ---------------------------------------------------------------------------


class FlaskMiddleware:
    """
    WSGI middleware for Flask that logs every HTTP request.

    Logs include: method, path, status_code, duration_seconds, request_id.
    Injects a request_id into structlog context and the response headers.

    Usage::

        from flask import Flask
        from autolog.middleware import FlaskMiddleware

        app = Flask(__name__)
        app.wsgi_app = FlaskMiddleware(app.wsgi_app)

    Args:
        app: The WSGI application.
        header_name: Response header for the request ID (default: X-Request-ID).
    """

    def __init__(
        self,
        app: Any,
        header_name: str = "X-Request-ID",
    ) -> None:
        self.app = app
        self.header_name = header_name
        self.logger = structlog.get_logger("autolog.middleware")

    def __call__(self, environ: dict, start_response: Callable) -> Any:
        request_id = uuid.uuid4().hex
        method = environ.get("REQUEST_METHOD", "?")
        path = environ.get("PATH_INFO", "/")
        query = environ.get("QUERY_STRING", "")

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        captured_status: Optional[str] = None

        def custom_start_response(status: str, headers: list, exc_info: Any = None) -> Any:
            nonlocal captured_status
            captured_status = status
            headers.append((self.header_name, request_id))
            return start_response(status, headers, exc_info)

        start = time.perf_counter()
        try:
            response = self.app(environ, custom_start_response)
            duration = time.perf_counter() - start

            status_code = int(captured_status.split(" ", 1)[0]) if captured_status else 0
            log_data: dict[str, Any] = {
                "method": method,
                "path": path,
                "status_code": status_code,
                "duration_seconds": round(duration, 4),
                "request_id": request_id,
            }
            if query:
                log_data["query"] = query

            level = "info"
            if status_code >= 500:
                level = "error"
            elif status_code >= 400:
                level = "warning"

            getattr(self.logger, level)("http_request", **log_data)
            return response

        except Exception as exc:
            duration = time.perf_counter() - start
            self.logger.error(
                "http_request",
                method=method,
                path=path,
                status_code=500,
                duration_seconds=round(duration, 4),
                request_id=request_id,
                exception_type=type(exc).__name__,
                exception_message=str(exc),
            )
            raise
        finally:
            structlog.contextvars.unbind_contextvars("request_id")
