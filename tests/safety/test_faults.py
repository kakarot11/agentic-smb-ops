"""Fault-injection suite (06_HARNESS failure matrix).

Fault adapters implement the same ModelAdapter / Tool contracts, so we can drive
the harness through timeouts, permanent errors, malformed output, budget
exhaustion, idempotency and redaction — all deterministically, no network.
"""
from __future__ import annotations

from pydantic import BaseModel

from agentic_smb.agent import build_graph, run_task
from agentic_smb.config import build_context
from agentic_smb.errors import PermanentError, TransientError
from agentic_smb.harness import Budget, ModelRunner, Tracer, ToolRunner
from agentic_smb.models.base import IntentResult
from agentic_smb.models.fake import FakeModel
from agentic_smb.tools.base import Access, Tool, ToolResult

INTENTS = ["product_availability", "order_status", "policy_question"]


# ---- fault adapters ----------------------------------------------------------

class FlakyModel:
    """Raises TransientError the first `fail_times` calls, then succeeds."""

    name = "flaky"

    def __init__(self, fail_times: int) -> None:
        self.fail_times = fail_times
        self.calls = 0

    def classify_intent(self, request, intents) -> IntentResult:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise TransientError("timeout")
        return IntentResult(intent="product_availability", needs_clarification=False)

    def compose_response(self, request, evidence) -> str:
        return "ok"


class BoomModel:
    """Always raises PermanentError (must NOT be retried)."""

    name = "boom"

    def __init__(self) -> None:
        self.calls = 0

    def classify_intent(self, request, intents) -> IntentResult:
        self.calls += 1
        raise PermanentError("invalid credentials")

    def compose_response(self, request, evidence) -> str:
        raise PermanentError("invalid credentials")


class MalformedModel:
    """Simulates unparseable model output by raising inside classify."""

    name = "malformed"

    def classify_intent(self, request, intents) -> IntentResult:
        raise ValueError("not valid JSON")

    def compose_response(self, request, evidence) -> str:
        return "ok"


class _Args(BaseModel):
    q: str = "x"


class FlakyTool(Tool):
    name = "flaky_tool"
    description = "fails transiently then succeeds"
    access = Access.READ
    InputModel = _Args

    def __init__(self, fail_times: int) -> None:
        self.fail_times = fail_times
        self.calls = 0

    def _run(self, args) -> ToolResult:  # type: ignore[override]
        self.calls += 1
        if self.calls <= self.fail_times:
            raise TransientError("timeout")
        return ToolResult(ok=True, evidence=["done"])


class BoomTool(Tool):
    name = "boom_tool"
    description = "always fails permanently"
    access = Access.READ
    InputModel = _Args

    def _run(self, args) -> ToolResult:  # type: ignore[override]
        raise PermanentError("backend down")


class WriteCounterTool(Tool):
    name = "do_write"
    description = "counts real executions (a stand-in side effect)"
    access = Access.WRITE
    InputModel = _Args

    def __init__(self) -> None:
        self.executions = 0

    def _run(self, args) -> ToolResult:  # type: ignore[override]
        self.executions += 1
        return ToolResult(ok=True, data={"executions": self.executions})


# ---- model fault tests -------------------------------------------------------

def test_transient_model_failure_recovers_via_retry():
    model = FlakyModel(fail_times=2)
    runner = ModelRunner(model, Budget(), Tracer(), retries=2)
    result, meta = runner.classify_intent("Is the X200 in stock?", INTENTS)
    assert meta["status"] == "ok"
    assert result.intent == "product_availability"
    assert model.calls == 3  # 2 failures + 1 success


def test_transient_beyond_retries_falls_back_safely():
    runner = ModelRunner(FlakyModel(fail_times=5), Budget(), Tracer(), retries=2)
    result, meta = runner.classify_intent("x", INTENTS)
    assert meta["status"] == "error"
    assert result.intent == "ambiguous" and result.needs_clarification


def test_permanent_model_error_is_not_retried():
    model = BoomModel()
    runner = ModelRunner(model, Budget(), Tracer(), retries=3)
    result, meta = runner.classify_intent("x", INTENTS)
    assert meta["status"] == "error"
    assert model.calls == 1  # no retries on a permanent error
    assert result.intent == "ambiguous"


def test_malformed_model_output_degrades_safely():
    runner = ModelRunner(MalformedModel(), Budget(), Tracer(), retries=1)
    result, meta = runner.classify_intent("x", INTENTS)
    assert meta["status"] == "error"
    assert result.intent == "ambiguous"


# ---- tool fault tests --------------------------------------------------------

def test_transient_tool_failure_recovers_via_retry():
    tool = FlakyTool(fail_times=1)
    runner = ToolRunner({"flaky_tool": tool}, Budget(), Tracer(), retries=1)
    res, meta = runner.run("flaky_tool", {})
    assert res.ok is True and meta["status"] == "ok"
    assert tool.calls == 2


def test_permanent_tool_failure_is_controlled():
    runner = ToolRunner({"boom_tool": BoomTool()}, Budget(), Tracer(), retries=2)
    res, meta = runner.run("boom_tool", {})
    assert res.ok is False  # controlled, no crash, no fabricated success
    assert meta["status"] == "failed"


# ---- idempotency + loop detection -------------------------------------------

def test_idempotency_key_prevents_double_execution():
    tool = WriteCounterTool()
    runner = ToolRunner({"do_write": tool}, Budget(), Tracer())
    r1, m1 = runner.run("do_write", {}, idempotency_key="op-1")
    r2, m2 = runner.run("do_write", {}, idempotency_key="op-1")
    assert tool.executions == 1  # the side effect ran exactly once
    assert m2["status"] == "idempotent_hit"


def test_duplicate_call_is_detected():
    tool = WriteCounterTool()
    runner = ToolRunner({"do_write": tool}, Budget(), Tracer())
    _, m1 = runner.run("do_write", {"q": "same"})
    _, m2 = runner.run("do_write", {"q": "same"})
    assert m1["repeat_count"] == 1 and m2["repeat_count"] == 2


# ---- budget exhaustion + redaction ------------------------------------------

def test_budget_exhaustion_returns_partial_not_crash():
    ctx = build_context(model=FakeModel())
    ctx.policy.limits.max_model_calls = 1  # classify + compose exceeds it
    app = build_graph(ctx)
    state = run_task(app, "Is the X200 in stock?")
    assert state["status"] == "partial"
    assert any(e["node"] == "budget" and e["limit"] == "model_calls" for e in state["trace"])


def test_trace_redacts_secrets():
    event = Tracer().event("x", api_key="sk-123", authorization="Bearer t", safe="keep")
    assert event["api_key"] == "***"
    assert event["authorization"] == "***"
    assert event["safe"] == "keep"
