"""Graph nodes + routing.

Nodes are plain functions of (state) -> partial-state update. They are bundled on
AgentNodes so they can close over the AgentContext (model, tools, store, config)
without LangGraph-specific plumbing. Each node appends a trace event.
"""
from __future__ import annotations

import re
import uuid

from ..config.loader import AgentContext
from .state import AgentState

# Order ids look like O1002.
_ORDER_RE = re.compile(r"\b[Oo]\d{3,}\b")


def _event(node: str, **data) -> dict:
    return {"node": node, **data}


class AgentNodes:
    def __init__(self, ctx: AgentContext) -> None:
        self.ctx = ctx

    # ---- nodes ---------------------------------------------------------------

    def validate_request(self, state: AgentState) -> dict:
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
                "trace": [_event("validate_request", ok=False, reason="empty")],
            }
        normalized = " ".join(raw.split())  # collapse whitespace
        return {
            "request_id": request_id,
            "request": normalized,
            "steps": steps,
            "status": "received",
            "trace": [_event("validate_request", ok=True)],
        }

    def classify_intent(self, state: AgentState) -> dict:
        res = self.ctx.model.classify_intent(state["request"], self.ctx.supported_intents)
        return {
            "intent": res.intent,
            "needs_clarification": res.needs_clarification,
            "clarification": res.clarification,
            "status": "classified",
            "steps": state.get("steps", 0) + 1,
            "trace": [_event("classify_intent", intent=res.intent,
                             needs_clarification=res.needs_clarification)],
        }

    def clarify_user(self, state: AgentState) -> dict:
        question = state.get("clarification") or "Could you provide more detail about your request?"
        return {
            "status": "clarify",
            "response": question,
            "unresolved": [question],
            "steps": state.get("steps", 0) + 1,
            "trace": [_event("clarify_user")],
        }

    def gather_context(self, state: AgentState) -> dict:
        """Retrieve evidence via read-only tools / policy lookup for the intent."""
        intent = state.get("intent")
        request = state["request"]
        evidence: list[str] = []
        error: str | None = None
        events: list[dict] = []

        if intent == "product_availability":
            evidence, error, ev = self._run_tool("product_lookup", {"query": request})
            events.append(ev)
        elif intent == "order_status":
            match = _ORDER_RE.search(request)
            if not match:
                error = "no order id found in the request"
                events.append(_event("tool", name="order_lookup", ok=False, error=error))
            else:
                evidence, error, ev = self._run_tool(
                    "order_lookup", {"order_id": match.group(0).upper()}
                )
                events.append(ev)
        elif intent == "policy_question":
            docs = self.ctx.store.search_policies(request)
            evidence = [d["text"] for d in docs]
            events.append(_event("retrieve", source="policies", count=len(docs)))
        else:
            error = f"unsupported intent '{intent}'"

        return {
            "evidence": evidence,
            "error": error,
            "steps": state.get("steps", 0) + 1,
            "trace": [_event("gather_context", intent=intent, evidence_count=len(evidence)), *events],
        }

    def compose_response(self, state: AgentState) -> dict:
        evidence = state.get("evidence") or []
        response = self.ctx.model.compose_response(state["request"], evidence)
        if evidence:
            status, unresolved = "completed", []
        else:
            # No evidence -> controlled failure; never fabricate success.
            status = "failed"
            unresolved = [state.get("error") or "no supporting information found"]
        return {
            "response": response,
            "status": status,
            "unresolved": unresolved,
            "steps": state.get("steps", 0) + 1,
            "trace": [_event("compose_response", status=status, grounded=bool(evidence))],
        }

    # ---- helpers -------------------------------------------------------------

    def _run_tool(self, name: str, args: dict) -> tuple[list[str], str | None, dict]:
        """Run an allowlisted tool; return (evidence, error, trace_event)."""
        tool = self.ctx.tools.get(name)
        if tool is None:
            err = f"tool '{name}' is not enabled for this business"
            return [], err, _event("tool", name=name, ok=False, error=err)
        result = tool.run(args)
        event = _event("tool", name=name, ok=result.ok, error=result.error)
        return (result.evidence, None, event) if result.ok else ([], result.error, event)

    # ---- routing -------------------------------------------------------------

    def route_after_validate(self, state: AgentState) -> str:
        return "END" if state.get("status") == "rejected" else "classify_intent"

    def route_after_classify(self, state: AgentState) -> str:
        intent = state.get("intent")
        if state.get("needs_clarification") or intent not in self.ctx.supported_intents:
            return "clarify_user"
        return "gather_context"
