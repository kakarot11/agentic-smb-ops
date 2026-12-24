"""Structured tracing: timestamps, durations, and redaction (06_HARNESS observability).

Events keep the `node` key (so Milestone 1 trace assertions still hold) and add
`ts` + optional `duration_ms`. `redact()` strips secret-looking values before
anything is recorded — logs must never leak credentials (08_SECURITY, NFR-04).
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

_SENSITIVE = ("api_key", "apikey", "authorization", "token", "secret", "password")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def redact(data: dict) -> dict:
    """Recursively replace values whose key looks sensitive with '***'."""
    out: dict = {}
    for key, value in data.items():
        if any(s in key.lower() for s in _SENSITIVE):
            out[key] = "***"
        elif isinstance(value, dict):
            out[key] = redact(value)
        else:
            out[key] = value
    return out


class _Timer:
    """Context manager; read `.ms` AFTER the `with` block for elapsed milliseconds."""

    def __enter__(self) -> "_Timer":
        self._start = time.perf_counter()
        self.ms = 0.0
        return self

    def __exit__(self, *exc) -> None:
        self.ms = (time.perf_counter() - self._start) * 1000.0


class Tracer:
    def timed(self) -> _Timer:
        return _Timer()

    def event(self, node: str, *, duration_ms: float | None = None, **data) -> dict:
        event: dict = {"node": node, "ts": now_iso()}
        if duration_ms is not None:
            event["duration_ms"] = round(duration_ms, 2)
        event.update(redact(data))
        return event
