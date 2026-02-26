"""
autolog.config - Configuration and structlog setup.

Provides configure() for customizing behavior and get_logger() for
obtaining pre-configured structlog loggers.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional, Sequence

import structlog


@dataclass
class AutologConfig:
    """Global configuration for autolog."""

    log_level: int = logging.DEBUG
    output_format: str = "console"  # "json" or "console"
    sensitive_patterns: List[str] = field(
        default_factory=lambda: ["password", "token", "secret", "key", "authorization"]
    )
    slow_threshold_seconds: float = 1.0
    max_arg_repr_length: int = 200
    log_args: bool = True
    log_return: bool = True
    log_duration: bool = True
    max_return_repr_length: int = 200

    _sensitive_re: Optional[re.Pattern] = field(default=None, init=False, repr=False)

    @property
    def sensitive_re(self) -> re.Pattern:
        if self._sensitive_re is None:
            pattern = "|".join(re.escape(p) for p in self.sensitive_patterns)
            self._sensitive_re = re.compile(pattern, re.IGNORECASE)
        return self._sensitive_re

    def is_sensitive(self, name: str) -> bool:
        return bool(self.sensitive_re.search(name))


# Module-level singleton
_config = AutologConfig()
_configured = False


def get_config() -> AutologConfig:
    """Return the current global configuration, auto-configuring if needed."""
    global _configured
    if not _configured:
        _apply_structlog_config(_config)
        _configured = True
    return _config


def configure(
    *,
    log_level: Optional[int] = None,
    output_format: Optional[str] = None,
    sensitive_patterns: Optional[Sequence[str]] = None,
    slow_threshold_seconds: Optional[float] = None,
    max_arg_repr_length: Optional[int] = None,
    max_return_repr_length: Optional[int] = None,
    log_args: Optional[bool] = None,
    log_return: Optional[bool] = None,
    log_duration: Optional[bool] = None,
) -> AutologConfig:
    """
    Configure autolog globally.

    Call this once at application startup. If never called, sensible defaults
    are used automatically.

    Args:
        log_level: Python logging level (e.g. logging.INFO).
        output_format: "json" for JSON lines, "console" for human-readable.
        sensitive_patterns: Substrings that mark parameter names as sensitive.
        slow_threshold_seconds: Duration above which a WARNING is emitted.
        max_arg_repr_length: Truncate argument repr beyond this length.
        max_return_repr_length: Truncate return value repr beyond this length.
        log_args: Whether to include function arguments in log entries.
        log_return: Whether to include return values in log entries.
        log_duration: Whether to include execution duration in log entries.

    Returns:
        The updated AutologConfig instance.
    """
    global _config, _configured

    if log_level is not None:
        _config.log_level = log_level
    if output_format is not None:
        if output_format not in ("json", "console"):
            raise ValueError(f"output_format must be 'json' or 'console', got {output_format!r}")
        _config.output_format = output_format
    if sensitive_patterns is not None:
        _config.sensitive_patterns = list(sensitive_patterns)
        _config._sensitive_re = None  # Reset compiled regex
    if slow_threshold_seconds is not None:
        _config.slow_threshold_seconds = slow_threshold_seconds
    if max_arg_repr_length is not None:
        _config.max_arg_repr_length = max_arg_repr_length
    if max_return_repr_length is not None:
        _config.max_return_repr_length = max_return_repr_length
    if log_args is not None:
        _config.log_args = log_args
    if log_return is not None:
        _config.log_return = log_return
    if log_duration is not None:
        _config.log_duration = log_duration

    _apply_structlog_config(_config)
    _configured = True
    return _config


def _apply_structlog_config(cfg: AutologConfig) -> None:
    """Apply structlog processor pipeline based on current config."""
    shared_processors: list = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
    ]

    if cfg.output_format == "json":
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    handler = logging.StreamHandler()
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(cfg.log_level)


def get_logger(name: Optional[str] = None) -> structlog.stdlib.BoundLogger:
    """
    Get a structlog logger, ensuring autolog is configured.

    Args:
        name: Logger name. If None, structlog determines it automatically.

    Returns:
        A bound structlog logger.
    """
    get_config()  # Ensure configured
    if name:
        return structlog.get_logger(name)
    return structlog.get_logger()
