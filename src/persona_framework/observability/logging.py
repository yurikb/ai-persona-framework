"""Structured JSON logging with a graceful-degradation trace decorator."""

import functools
import json
import sys
import threading
from datetime import datetime, timezone
from typing import Any, Callable

_lock = threading.Lock()


def _emit(level: str, event: str, fields: dict[str, Any]) -> None:
    record = {"ts": datetime.now(timezone.utc).isoformat(), "level": level, "event": event}
    record.update(fields)
    try:
        with _lock:
            sys.stdout.write(json.dumps(record) + "\n")
    except Exception:  # noqa: BLE001 - logging must never raise
        pass


def info(event: str, **fields: Any) -> None:
    _emit("INFO", event, fields)


def warn(event: str, **fields: Any) -> None:
    _emit("WARN", event, fields)


def error(event: str, **fields: Any) -> None:
    _emit("ERROR", event, fields)


def trace(fn: Callable) -> Callable:
    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - log then re-raise, unchanged behavior
            error("trace.exception", fn=fn.__name__, error=str(exc))
            raise

    return wrapper