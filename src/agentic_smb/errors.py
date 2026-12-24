"""Shared error taxonomy.

Dependency-free so every layer can import it without cycles. The transient vs.
permanent split is what lets the runtime decide WHAT to retry (06_HARNESS):
retrying a timeout can help; retrying a validation error cannot.
"""
from __future__ import annotations


class TransientError(Exception):
    """A temporary failure worth a bounded retry (timeout, rate limit, 5xx)."""


class PermanentError(Exception):
    """A definite failure; retrying will not help (bad input, not found)."""


class BudgetExhausted(Exception):
    """A per-run execution budget limit was hit; stop and report partial."""

    def __init__(self, limit_name: str, detail: str = "") -> None:
        self.limit_name = limit_name
        super().__init__(detail or f"budget exhausted: {limit_name}")
