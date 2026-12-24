"""Assemble and compile the LangGraph, plus small run helpers.

Graph topology (Milestone 1 subset of 05_AGENT design):

    START -> validate_request -> (rejected? END)
                              -> classify_intent -> (ambiguous/unsupported? clarify_user -> END)
                                                 -> gather_context -> compose_response -> END
"""
from __future__ import annotations

import sqlite3
import uuid

from langgraph.graph import END, START, StateGraph

from ..config.loader import AgentContext
from ..harness.runtime import Runtime
from .nodes import AgentNodes
from .state import AgentState

# In-memory checkpointer name varies across langgraph versions; import defensively.
try:  # newer
    from langgraph.checkpoint.memory import InMemorySaver as _MemorySaver
except ImportError:  # older
    from langgraph.checkpoint.memory import MemorySaver as _MemorySaver


def build_graph(ctx: AgentContext, checkpointer=None):
    """Build and compile the agent graph. Defaults to an in-memory checkpointer."""
    nodes = AgentNodes(ctx)
    g = StateGraph(AgentState)

    g.add_node("validate_request", nodes.validate_request)
    g.add_node("classify_intent", nodes.classify_intent)
    g.add_node("clarify_user", nodes.clarify_user)
    g.add_node("gather_context", nodes.gather_context)
    g.add_node("compose_response", nodes.compose_response)

    g.add_edge(START, "validate_request")
    g.add_conditional_edges(
        "validate_request",
        nodes.route_after_validate,
        {"classify_intent": "classify_intent", "END": END},
    )
    g.add_conditional_edges(
        "classify_intent",
        nodes.route_after_classify,
        {"clarify_user": "clarify_user", "gather_context": "gather_context", "END": END},
    )
    g.add_edge("clarify_user", END)
    g.add_conditional_edges(
        "gather_context",
        nodes.route_after_gather,
        {"compose_response": "compose_response", "END": END},
    )
    g.add_edge("compose_response", END)

    compiled = g.compile(checkpointer=checkpointer or _MemorySaver())
    compiled.smb_context = ctx  # stash ctx so run_task can build a per-run Runtime
    return compiled


def sqlite_checkpointer(path: str = "agent_checkpoints.sqlite"):
    """Persistent checkpointer backed by a local SQLite file (used by API/CLI)."""
    from langgraph.checkpoint.sqlite import SqliteSaver

    conn = sqlite3.connect(path, check_same_thread=False)
    saver = SqliteSaver(conn)
    saver.setup()
    return saver


def new_thread_id() -> str:
    return str(uuid.uuid4())


def run_task(compiled, request: str, thread_id: str | None = None) -> AgentState:
    """Invoke the compiled graph for one request; returns the final state.

    Builds a fresh per-run Runtime (budget + tracer + runners) and injects it via
    config["configurable"] — run-scoped dependencies that must NOT be shared
    across requests or persisted in checkpointed state.
    """
    tid = thread_id or new_thread_id()
    ctx = compiled.smb_context
    runtime = Runtime.create(
        model=ctx.model,
        tools=ctx.tools,
        policy=ctx.policy_engine,
        limits=ctx.policy.limits,
    )
    state_in: AgentState = {
        "request": request,
        "thread_id": tid,
        "steps": 0,
        "evidence": [],
        "trace": [],
    }
    config = {"configurable": {"thread_id": tid, "runtime": runtime}}
    return compiled.invoke(state_in, config=config)
