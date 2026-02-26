"""
autolog demo - Run with: python -m autolog

Demonstrates the decorator, context manager, and configuration features.
"""

from __future__ import annotations

import logging
import time

from autolog import configure, get_logger, log, LogContext


def main() -> None:
    # ── Configure autolog ──────────────────────────────────────────────
    configure(
        log_level=logging.DEBUG,
        output_format="console",
        slow_threshold_seconds=0.5,
    )

    logger = get_logger("demo")
    logger.info("autolog_demo_start", message="Starting autolog demonstration")

    # ── 1. Basic decorator usage ──────────────────────────────────────
    print("\n=== 1. Basic @log decorator ===\n")

    @log
    def greet(name: str, greeting: str = "Hello") -> str:
        return f"{greeting}, {name}!"

    greet("World")
    greet("Alice", greeting="Hi")

    # ── 2. Sensitive parameter masking ────────────────────────────────
    print("\n=== 2. Sensitive parameter masking ===\n")

    @log
    def authenticate(username: str, password: str, api_token: str = "") -> bool:
        return username == "admin"

    authenticate("admin", "super-secret-123", api_token="tok_abc123")

    # ── 3. Exception logging ─────────────────────────────────────────
    print("\n=== 3. Exception logging ===\n")

    @log
    def risky_division(a: float, b: float) -> float:
        return a / b

    risky_division(10, 3)
    try:
        risky_division(1, 0)
    except ZeroDivisionError:
        print("  (exception caught in demo)")

    # ── 4. Slow function detection ───────────────────────────────────
    print("\n=== 4. Slow function detection (threshold=0.5s) ===\n")

    @log
    def slow_operation(seconds: float) -> str:
        time.sleep(seconds)
        return "done"

    slow_operation(0.1)   # Fast - DEBUG level
    slow_operation(0.6)   # Slow - WARNING level

    # ── 5. LogContext with correlation ID ─────────────────────────────
    print("\n=== 5. LogContext with correlation ID ===\n")

    with LogContext(user_id="u-42", action="checkout") as ctx:
        logger.info("context_demo", message="Inside context block")

        @log
        def process_item(item_id: int) -> str:
            return f"processed-{item_id}"

        process_item(101)
        process_item(102)

        # Nested context
        with LogContext(step="payment"):
            logger.info("nested_context", message="Inside nested context")

    logger.info("outside_context", message="Context fields are cleaned up")

    # ── 6. Decorator with options ─────────────────────────────────────
    print("\n=== 6. Decorator with custom options ===\n")

    @log(level="info", log_return=False)
    def fetch_data(url: str) -> dict:
        return {"status": 200, "data": list(range(100))}

    fetch_data("https://api.example.com/data")

    # ── Done ──────────────────────────────────────────────────────────
    print("\n=== Demo complete ===\n")
    logger.info("autolog_demo_end", message="Demonstration finished")


if __name__ == "__main__":
    main()
