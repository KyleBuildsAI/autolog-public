"""
autolog.decorator - The @log decorator for automatic function logging.

Captures function name, arguments (with sensitive masking), return values,
execution duration, and exceptions. Uses adaptive log levels.
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import time
from typing import Any, Callable, Optional, TypeVar, Union, overload

import structlog

from autolog.config import AutologConfig, get_config

F = TypeVar("F", bound=Callable[..., Any])


def _truncate(value: str, max_length: int) -> str:
    """Truncate a string representation, adding an ellipsis if needed."""
    if len(value) <= max_length:
        return value
    return value[: max_length - 3] + "..."


def _safe_repr(obj: Any, max_length: int) -> str:
    """Safely produce a truncated repr of an object."""
    try:
        r = repr(obj)
    except Exception:
        r = f"<repr error: {type(obj).__name__}>"
    return _truncate(r, max_length)


def _build_args_dict(
    func: Callable,
    args: tuple,
    kwargs: dict,
    cfg: AutologConfig,
) -> dict[str, Any]:
    """
    Build a dictionary of argument names to (possibly masked) values.
    """
    sig = inspect.signature(func)
    bound = sig.bind(*args, **kwargs)
    bound.apply_defaults()

    result = {}
    for name, value in bound.arguments.items():
        if cfg.is_sensitive(name):
            result[name] = "***REDACTED***"
        else:
            result[name] = _safe_repr(value, cfg.max_arg_repr_length)
    return result


def _determine_level(duration: float, cfg: AutologConfig) -> str:
    """Choose log level based on execution duration."""
    if duration > cfg.slow_threshold_seconds:
        return "warning"
    return "debug"


@overload
def log(func: F) -> F: ...


@overload
def log(
    *,
    level: Optional[str] = None,
    log_args: Optional[bool] = None,
    log_return: Optional[bool] = None,
    log_duration: Optional[bool] = None,
    slow_threshold: Optional[float] = None,
) -> Callable[[F], F]: ...


def log(
    func: Optional[F] = None,
    *,
    level: Optional[str] = None,
    log_args: Optional[bool] = None,
    log_return: Optional[bool] = None,
    log_duration: Optional[bool] = None,
    slow_threshold: Optional[float] = None,
) -> Union[F, Callable[[F], F]]:
    """
    Decorator that automatically logs function calls.

    Can be used bare (@log) or with arguments (@log(level="info")).

    Features:
        - Logs function name and module
        - Captures arguments with sensitive parameter masking
        - Captures return value (truncated if large)
        - Measures execution duration
        - Adaptive log levels: DEBUG normally, WARNING if slow, ERROR on exception

    Args:
        func: The function to decorate (when used as @log without parens).
        level: Force a specific log level ("debug", "info", "warning", "error").
        log_args: Override global config for argument logging.
        log_return: Override global config for return value logging.
        log_duration: Override global config for duration logging.
        slow_threshold: Override global slow threshold in seconds.
    """

    def decorator(fn: F) -> F:
        logger = structlog.get_logger(fn.__module__)
        is_async = asyncio.iscoroutinefunction(fn)

        @functools.wraps(fn)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            return await _execute(fn, args, kwargs, logger, is_async=True)

        @functools.wraps(fn)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            return _execute(fn, args, kwargs, logger, is_async=False)

        def _execute(
            fn: Callable,
            args: tuple,
            kwargs: dict,
            logger: structlog.stdlib.BoundLogger,
            is_async: bool,
        ) -> Any:
            cfg = get_config()
            effective_log_args = log_args if log_args is not None else cfg.log_args
            effective_log_return = log_return if log_return is not None else cfg.log_return
            effective_log_duration = log_duration if log_duration is not None else cfg.log_duration
            effective_threshold = slow_threshold if slow_threshold is not None else cfg.slow_threshold_seconds

            func_name = f"{fn.__module__}.{fn.__qualname__}"
            entry_data: dict[str, Any] = {"function": func_name}

            if effective_log_args:
                try:
                    entry_data["args"] = _build_args_dict(fn, args, kwargs, cfg)
                except Exception:
                    entry_data["args"] = "<failed to capture>"

            logger.debug("call_start", **entry_data)

            start = time.perf_counter()
            try:
                result = fn(*args, **kwargs)
                duration = time.perf_counter() - start

                exit_data: dict[str, Any] = {"function": func_name}
                if effective_log_duration:
                    exit_data["duration_seconds"] = round(duration, 4)
                if effective_log_return:
                    exit_data["return"] = _safe_repr(result, cfg.max_return_repr_length)

                effective_level = level or _determine_level(duration, cfg)
                if effective_level == "warning" and level is None:
                    exit_data["slow"] = True
                    exit_data["threshold_seconds"] = effective_threshold

                getattr(logger, effective_level)("call_end", **exit_data)
                return result

            except Exception as exc:
                duration = time.perf_counter() - start
                error_data: dict[str, Any] = {
                    "function": func_name,
                    "exception_type": type(exc).__name__,
                    "exception_message": str(exc),
                }
                if effective_log_duration:
                    error_data["duration_seconds"] = round(duration, 4)

                logger.error("call_error", **error_data)
                raise

        async def _async_execute(
            fn: Callable,
            args: tuple,
            kwargs: dict,
            logger: structlog.stdlib.BoundLogger,
        ) -> Any:
            cfg = get_config()
            effective_log_args = log_args if log_args is not None else cfg.log_args
            effective_log_return = log_return if log_return is not None else cfg.log_return
            effective_log_duration = log_duration if log_duration is not None else cfg.log_duration
            effective_threshold = slow_threshold if slow_threshold is not None else cfg.slow_threshold_seconds

            func_name = f"{fn.__module__}.{fn.__qualname__}"
            entry_data: dict[str, Any] = {"function": func_name}

            if effective_log_args:
                try:
                    entry_data["args"] = _build_args_dict(fn, args, kwargs, cfg)
                except Exception:
                    entry_data["args"] = "<failed to capture>"

            logger.debug("call_start", **entry_data)

            start = time.perf_counter()
            try:
                result = await fn(*args, **kwargs)
                duration = time.perf_counter() - start

                exit_data: dict[str, Any] = {"function": func_name}
                if effective_log_duration:
                    exit_data["duration_seconds"] = round(duration, 4)
                if effective_log_return:
                    exit_data["return"] = _safe_repr(result, cfg.max_return_repr_length)

                effective_level = level or _determine_level(duration, cfg)
                if effective_level == "warning" and level is None:
                    exit_data["slow"] = True
                    exit_data["threshold_seconds"] = effective_threshold

                getattr(logger, effective_level)("call_end", **exit_data)
                return result

            except Exception as exc:
                duration = time.perf_counter() - start
                error_data: dict[str, Any] = {
                    "function": func_name,
                    "exception_type": type(exc).__name__,
                    "exception_message": str(exc),
                }
                if effective_log_duration:
                    error_data["duration_seconds"] = round(duration, 4)

                logger.error("call_error", **error_data)
                raise

        if is_async:
            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                return await _async_execute(fn, args, kwargs, logger)
            return async_wrapper  # type: ignore[return-value]
        else:
            @functools.wraps(fn)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                return _execute(fn, args, kwargs, logger, is_async=False)
            return sync_wrapper  # type: ignore[return-value]

    if func is not None:
        return decorator(func)
    return decorator
