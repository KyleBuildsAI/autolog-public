"""
autolog - Structured logging with auto-capture decorators.

Zero-config structured logging that captures function arguments, return values,
exceptions, and execution duration automatically.
"""

__version__ = "0.1.0"

from autolog.decorator import log
from autolog.config import configure, get_logger
from autolog.context import LogContext
from autolog.middleware import FastAPIMiddleware

__all__ = [
    "log",
    "configure",
    "get_logger",
    "LogContext",
    "FastAPIMiddleware",
]
