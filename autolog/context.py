"""
autolog.context - LogContext context manager for correlation and scoped fields.

Provides thread-safe context propagation using structlog's contextvars support.
All log entries within a LogContext block automatically include the bound fields.
"""

from __future__ import annotations

import uuid
from typing import Any, Optional

import structlog


class LogContext:
    """
    Context manager that binds structured fields to all log entries within its scope.

    Automatically generates a correlation_id (UUID4) unless one is provided.
    All additional keyword arguments are bound as context fields. Fields are
    cleaned up when the context exits, restoring the previous state.

    Thread-safe: uses structlog's contextvars backend, which is safe across
    threads and async tasks.

    Usage::

        with LogContext(user_id="u-123", action="checkout"):
            logger.info("processing")   # includes user_id, action, correlation_id

        # Nested contexts inherit and extend:
        with LogContext(request_id="r-1"):
            with LogContext(step="validate"):
                logger.info("validating")  # includes request_id, step, correlation_id

    Args:
        correlation_id: Explicit correlation ID. Auto-generated UUID4 if None.
        **fields: Arbitrary key-value pairs to bind to the logging context.
    """

    def __init__(
        self,
        correlation_id: Optional[str] = None,
        **fields: Any,
    ) -> None:
        self.correlation_id = correlation_id or uuid.uuid4().hex
        self.fields = fields
        self._token: Optional[Any] = None
        self._previous_ctx: dict[str, Any] = {}

    def __enter__(self) -> "LogContext":
        # Capture existing context so we can restore on exit
        self._previous_ctx = structlog.contextvars.get_contextvars().copy()

        # Bind our fields
        all_fields = {"correlation_id": self.correlation_id, **self.fields}
        structlog.contextvars.bind_contextvars(**all_fields)
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        # Unbind our fields
        keys_to_unbind = {"correlation_id", *self.fields.keys()}
        # Only unbind keys that were not in the previous context
        new_keys = keys_to_unbind - set(self._previous_ctx.keys())
        if new_keys:
            structlog.contextvars.unbind_contextvars(*new_keys)

        # Restore any previous values we may have overwritten
        overwritten = {
            k: v for k, v in self._previous_ctx.items() if k in keys_to_unbind
        }
        if overwritten:
            structlog.contextvars.bind_contextvars(**overwritten)

        return None

    async def __aenter__(self) -> "LogContext":
        return self.__enter__()

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        return self.__exit__(exc_type, exc_val, exc_tb)

    def bind(self, **fields: Any) -> None:
        """Dynamically bind additional fields within this context."""
        self.fields.update(fields)
        structlog.contextvars.bind_contextvars(**fields)
