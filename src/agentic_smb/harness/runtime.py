"""Execution runtime: budgeted, timed, retrying wrappers around model + tools.

Nodes never call the model/tools directly anymore — they go through a ModelRunner
and ToolRunner that:
  * charge the per-run Budget (and raise BudgetExhausted when a ceiling is hit),
  * time the call for the trace,
  * retry ONLY transient failures a bounded number of times,
  * normalize any remaining failure into a controlled result (never a crash, never
    a fabricated success),
  * (tools) short-circuit a repeated side-effecting call via an idempotency cache.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, TypeVar

from ..errors import TransientError
from ..models.base import IntentResult, ModelAdapter
from ..tools.base import Tool, ToolResult
from .limits import Budget
from .policies import PolicyEngine
from .tracing import Tracer

T = TypeVar("T")

_FALLBACK_CLARIFICATION = "Sorry — I had trouble understanding that. Could you rephrase your request?"
_FALLBACK_RESPONSE = (
    "I couldn't complete that reliably just now. A team member will follow up."
)


def with_retries(
    fn: Callable[[], T],
    *,
    retries: int = 1,
    backoff_s: float = 0.0,
    retry_on: tuple[type[Exception], ...] = (TransientError,),
) -> T:
    """Call fn, retrying up to `retries` times on `retry_on`. Other errors propagate."""
    attempt = 0
    while True:
        try:
            return fn()
        except retry_on:
            if attempt >= retries:
                raise
            if backoff_s:
                time.sleep(backoff_s * (2 ** attempt))  # exponential backoff
            attempt += 1


class ModelRunner:
    def __init__(
        self,
        model: ModelAdapter,
        budget: Budget,
        tracer: Tracer,
        *,
        retries: int = 1,
        backoff_s: float = 0.0,
    ) -> None:
        self.model = model
        self.budget = budget
        self.tracer = tracer
        self.retries = retries
        self.backoff_s = backoff_s

    def classify_intent(self, request: str, intents: list[str]) -> tuple[IntentResult, dict]:
        self.budget.charge_model()  # may raise BudgetExhausted (propagates to node)
        with self.tracer.timed() as t:
            try:
                result = with_retries(
                    lambda: self.model.classify_intent(request, intents),
                    retries=self.retries,
                    backoff_s=self.backoff_s,
                )
                status, error = "ok", None
            except Exception as exc:  # controlled fallback; budget already charged
                result = IntentResult(
                    intent="ambiguous", needs_clarification=True, clarification=_FALLBACK_CLARIFICATION
                )
                status, error = "error", str(exc)
        meta = {"duration_ms": t.ms, "status": status}
        if error:
            meta["error"] = error
        return result, meta

    def compose_response(self, request: str, evidence: list[str]) -> tuple[str, dict]:
        self.budget.charge_model()
        with self.tracer.timed() as t:
            try:
                text = with_retries(
                    lambda: self.model.compose_response(request, evidence),
                    retries=self.retries,
                    backoff_s=self.backoff_s,
                )
                status, error = "ok", None
            except Exception as exc:
                text, status, error = _FALLBACK_RESPONSE, "error", str(exc)
        meta = {"duration_ms": t.ms, "status": status}
        if error:
            meta["error"] = error
        return text, meta


class ToolRunner:
    def __init__(
        self,
        tools: dict[str, Tool],
        budget: Budget,
        tracer: Tracer,
        *,
        policy: PolicyEngine | None = None,
        retries: int = 1,
        backoff_s: float = 0.0,
    ) -> None:
        self.tools = tools
        self.budget = budget
        self.tracer = tracer
        self.policy = policy
        self.retries = retries
        self.backoff_s = backoff_s
        self._idempotency: dict[str, ToolResult] = {}

    def run(self, name: str, args: dict, *, idempotency_key: str | None = None) -> tuple[ToolResult, dict]:
        # 1. Idempotency: a repeated side-effecting call returns the cached result.
        if idempotency_key is not None and idempotency_key in self._idempotency:
            return self._idempotency[idempotency_key], {"duration_ms": 0.0, "status": "idempotent_hit"}

        self.budget.charge_tool()  # may raise BudgetExhausted

        # 2. Allowlist (default-deny): never run a tool not enabled for this business.
        tool = self.tools.get(name)
        if tool is None:
            res = ToolResult(ok=False, error=f"tool '{name}' is not enabled for this business")
            return res, {"duration_ms": 0.0, "status": "not_allowed"}

        # 3. Loop/duplicate detection signature.
        signature = f"{name}:{sorted(args.items())}"
        repeat_count = self.budget.note_tool_signature(signature)

        # 4. Execute: transient failures retried; Tool.run normalizes the rest.
        with self.tracer.timed() as t:
            try:
                res = with_retries(
                    lambda: tool.run(args), retries=self.retries, backoff_s=self.backoff_s
                )
                status = "ok" if res.ok else "failed"
            except Exception as exc:  # transient persisted past retries
                res = ToolResult(ok=False, error=f"tool '{name}' failed after retries: {exc}")
                status = "error"

        meta = {"duration_ms": t.ms, "status": status, "repeat_count": repeat_count}
        if idempotency_key is not None and res.ok:
            self._idempotency[idempotency_key] = res
        return res, meta


@dataclass
class Runtime:
    """Per-run bundle of runners + shared budget/tracer, injected via graph config."""

    model: ModelRunner
    tools: ToolRunner
    tracer: Tracer
    budget: Budget

    @classmethod
    def create(cls, model, tools, policy, limits, *, retries: int = 1, backoff_s: float = 0.0) -> "Runtime":
        budget = Budget.from_limits(limits)
        tracer = Tracer()
        return cls(
            model=ModelRunner(model, budget, tracer, retries=retries, backoff_s=backoff_s),
            tools=ToolRunner(tools, budget, tracer, policy=policy, retries=retries, backoff_s=backoff_s),
            tracer=tracer,
            budget=budget,
        )
