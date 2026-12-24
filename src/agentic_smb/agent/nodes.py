"""Graph nodes + routing.

Nodes are methods of (state, config) -> partial-state update. They never touch
the model/tools directly: they pull the per-run Runtime from
config["configurable"]["runtime"] and go through its budgeted, timed, retrying
runners. The @budgeted decorator charges a graph step and converts any
BudgetExhausted into a controlled `partial` result (never a crash mid-run).
"""
from __future__ import annotations

import re
import uuid
from functools import wraps

from ..config.loader import AgentContext
from ..errors import BudgetExhausted
from ..harness.runtime import Runtime
from .state import AgentState

# Order ids look like O1002.
_ORDER_RE = re.compile(r"\b[Oo]\d{3,}\b")


def _runtime(config) -> Runtime:
    return config["configurable"]["runtime"]


def budgeted(fn):
    """Charge a graph step; on BudgetExhausted return a controlled partial result."""

    @wraps(fn)
    def wrapper(self, state: AgentState, config):
        rt = _runtime(config)
        try:
            rt.budget.charge_step()
            return fn(self, state, config)
        except BudgetExhausted as exc:
            return {
                "status": "partial",
                "unresolved": [f"stopped early: budget exhausted ({exc.limit_name})"],
                "trace": [rt.tracer.event("budget", status="exhausted", limit=exc.limit_name)],
            }

    return wrapper


class AgentNodes:
    def __init__(self, ctx: AgentContext) -> None:
        self.ctx = ctx

    # ---- nodes ---------------------------------------------------------------

    @budgeted
    def validate_request(self, state: AgentState, config) -> dict:
        rt = _runtime(config)
        raw = (state.get("request") or "").strip()
        request_id = state.get("request_id") or str(uuid.uuid4())
        steps = state.get("steps", 0) + 1
        if not raw:
            return {
                "request_id": request_id,
                "steps": steps,
                "status": "rejected",
                "response": "Please provide a request so I can help.",
                "error": "empty request",
                "trace": [rt.tracer.event("validate_request", ok=False, reason="empty")],
            }
        normalized = " ".join(raw.split())
        return {
            "request_id": request_id,
            "request": normalized,
            "steps": steps,
            "status": "received",
            "trace": [rt.tracer.event("validate_request", ok=True)],
        }

    @budgeted
    def classify_intent(self, state: AgentState, config) -> dict:
        rt = _runtime(config)
        res, meta = rt.model.classify_intent(state["request"], self.ctx.supported_intents)
        return {
            "intent": res.intent,
            "needs_clarification": res.needs_clarification,
            "clarification": res.clarification,
            "status": "classified",
            "steps": state.get("steps", 0) + 1,
            "trace": [
                rt.tracer.event(
                    "classify_intent",
                    intent=res.intent,
                    needs_clarification=res.needs_clarification,
                    duration_ms=meta.get("duration_ms"),
                    status=meta.get("status", "ok"),
                )
            ],
        }

    @budgeted
    def clarify_user(self, state: AgentState, config) -> dict:
        rt = _runtime(config)
        question = state.get("clarification") or "Could you provide more detail about your request?"
        return {
            "status": "clarify",
            "response": question,
            "unresolved": [question],
            "steps": state.get("steps", 0) + 1,
            "trace": [rt.tracer.event("clarify_user")],
        }

    @budgeted
    def gather_context(self, state: AgentState, config) -> dict:
        """Retrieve evidence via read-only tools / policy lookup for the intent."""
        rt = _runtime(config)
        intent = state.get("intent")
        request = state["request"]
        evidence: list[str] = []
        error: str | None = None
        events: list[dict] = []

        if intent == "product_availability":
            res, meta = rt.tools.run("product_lookup", {"query": request})
            evidence = res.evidence if res.ok else []
            error = None if res.ok else res.error
            events.append(
                rt.tracer.event("tool", name="product_lookup", ok=res.ok, error=res.error,
                                duration_ms=meta.get("duration_ms"), status=meta.get("status"))
            )
        elif intent == "order_status":
            match = _ORDER_RE.search(request)
            if not match:
                error = "no order id found in the request"
                events.append(rt.tracer.event("tool", name="order_lookup", ok=False, error=error))
            else:
                res, meta = rt.tools.run("order_lookup", {"order_id": match.group(0).upper()})
                evidence = res.evidence if res.ok else []
                error = None if res.ok else res.error
                events.append(
                    rt.tracer.event("tool", name="order_lookup", ok=res.ok, error=res.error,
                                    duration_ms=meta.get("duration_ms"), status=meta.get("status"))
                )
        elif intent == "policy_question":
            docs = self.ctx.store.search_policies(request)
            evidence = [d["text"] for d in docs]
            events.append(rt.tracer.event("retrieve", source="policies", count=len(docs)))
        else:
            error = f"unsupported intent '{intent}'"

        return {
            "evidence": evidence,
            "error": error,
            "steps": state.get("steps", 0) + 1,
            "trace": [
                rt.tracer.event("gather_context", intent=intent, evidence_count=len(evidence)),
                *events,
            ],
        }

    @budgeted
    def compose_response(self, state: AgentState, config) -> dict:
        rt = _runtime(config)
        evidence = state.get("evidence") or []
        response, meta = rt.model.compose_response(state["request"], evidence)
        if evidence:
            status, unresolved = "completed", []
        else:
            status = "failed"
            unresolved = [state.get("error") or "no supporting information found"]
        return {
            "response": response,
            "status": status,
            "unresolved": unresolved,
            "steps": state.get("steps", 0) + 1,
            "trace": [
                rt.tracer.event("compose_response", status=status, grounded=bool(evidence),
                                duration_ms=meta.get("duration_ms"))
            ],
        }

    # ---- routing -------------------------------------------------------------

    def route_after_validate(self, state: AgentState) -> str:
        return "END" if state.get("status") in ("rejected", "partial") else "classify_intent"

    def route_after_classify(self, state: AgentState) -> str:
        if state.get("status") == "partial":
            return "END"
        intent = state.get("intent")
        if state.get("needs_clarification") or intent not in self.ctx.supported_intents:
            return "clarify_user"
        return "gather_context"

    def route_after_gather(self, state: AgentState) -> str:
        return "END" if state.get("status") == "partial" else "compose_response"
