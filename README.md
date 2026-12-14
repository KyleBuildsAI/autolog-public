# autolog

AI-assisted prototype &middot; [Download source](https://github.com/KyleBuildsAI/autolog-public/archive/refs/heads/main.zip)

Run the setup commands from the extracted project folder in a Python virtual environment.

Structured logging with auto-capture decorators. Log function arguments, return values, exceptions, and execution duration with zero configuration.

## Install

```bash
pip install -e .
```

## Quick Start

```python
from autolog import log

@log
def process_order(order_id: str, amount: float) -> dict:
    return {"status": "completed", "order_id": order_id}

process_order("ord-123", 49.99)
# => DEBUG  [call_start] function=__main__.process_order args={'order_id': "'ord-123'", 'amount': '49.99'}
# => DEBUG  [call_end]   function=__main__.process_order duration_seconds=0.0001 return="{'status': 'completed', ...}"
```

That's it. No setup, no configuration, no boilerplate.

## Features

- **Zero config** - works out of the box with sensible defaults
- **Auto-capture** - function name, args, return value, duration, exceptions
- **Sensitive masking** - parameters named password, token, secret, key are redacted
- **Adaptive levels** - DEBUG for normal calls, WARNING if slow, ERROR on exception
- **Correlation IDs** - LogContext binds request-scoped fields to all log entries
- **Framework middleware** - FastAPI and Flask middleware with request ID injection
- **Async support** - works with both sync and async functions
- **Structured output** - JSON or human-readable console format via structlog

## Configuration

```python
import logging
from autolog import configure

configure(
    log_level=logging.INFO,           # Minimum log level
    output_format="json",             # "json" or "console"
    sensitive_patterns=["password", "token", "secret", "key", "ssn"],
    slow_threshold_seconds=2.0,       # Warn if function takes longer
    max_arg_repr_length=300,          # Truncate long argument reprs
    log_args=True,                    # Include arguments in logs
    log_return=True,                  # Include return values in logs
    log_duration=True,                # Include execution duration
)
```

## Decorator Options

```python
@log                                  # Use defaults
@log(level="info")                    # Force INFO level
@log(log_return=False)                # Skip return value logging
@log(slow_threshold=5.0)             # Custom slow threshold
@log(log_args=False, log_return=False) # Minimal logging
```

## Sensitive Parameter Masking

Any parameter whose name contains `password`, `token`, `secret`, or `key` is automatically redacted:

```python
@log
def login(username: str, password: str, api_token: str = ""):
    ...

login("admin", "hunter2", api_token="sk-abc123")
# args: {'username': "'admin'", 'password': '***REDACTED***', 'api_token': '***REDACTED***'}
```

## Context Manager

Bind correlation IDs and custom fields to all log entries within a block:

```python
from autolog import LogContext, get_logger

logger = get_logger()

with LogContext(user_id="u-42", action="checkout"):
    logger.info("starting")        # includes user_id, action, correlation_id
    process_order("ord-1", 29.99)  # decorator logs also include these fields

    with LogContext(step="payment"):
        logger.info("charging")    # includes all parent + step fields
```

## FastAPI Middleware

```python
from fastapi import FastAPI
from autolog import FastAPIMiddleware, configure

configure(output_format="json")

app = FastAPI()
app.add_middleware(FastAPIMiddleware)

@app.get("/health")
def health():
    return {"status": "ok"}

# Every request logs: method, path, status_code, duration_seconds, request_id
# Response includes X-Request-ID header
```

## Flask Middleware

```python
from flask import Flask
from autolog.middleware import FlaskMiddleware

app = Flask(__name__)
app.wsgi_app = FlaskMiddleware(app.wsgi_app)
```

## Async Support

The `@log` decorator works transparently with async functions:

```python
@log
async def fetch_user(user_id: str) -> dict:
    user = await db.get_user(user_id)
    return user
```

## Demo

```bash
python -m autolog
```

## License

MIT
