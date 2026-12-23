"""Integration tests: the whole compiled graph, end-to-end, on the FakeModel.

Maps to the MVP acceptance criteria in 03_REQUIREMENTS and the M1 scenario subset.
"""
from __future__ import annotations

from agentic_smb.agent import build_graph, run_task


def test_happy_path_completes_grounded(graph):
    state = run_task(graph, "Is the X200 in stock?")
    assert state["status"] == "completed"
    assert state["intent"] == "product_availability"
    assert "X200" in state["response"]
    assert state.get("thread_id")  # every run has a correlation id
    nodes = [e["node"] for e in state["trace"]]
    assert nodes[0] == "validate_request" and "compose_response" in nodes


def test_clarification_path(graph):
    state = run_task(graph, "hello there")
    assert state["status"] == "clarify"
    assert state["intent"] == "ambiguous"
    assert state["response"]  # the clarification question
    assert any(e["node"] == "clarify_user" for e in state["trace"])


def test_tool_failure_is_controlled_no_fabrication(graph):
    state = run_task(graph, "Is the ZZZ9 widget in stock?")
    assert state["status"] == "failed"
    assert "couldn't" in state["response"].lower()
    assert state["unresolved"]
    assert any(e.get("node") == "tool" and e.get("ok") is False for e in state["trace"])


def test_order_status_path(graph):
    state = run_task(graph, "Where is my order O1002?")
    assert state["status"] == "completed"
    assert "O1002" in state["response"]


def test_policy_path(graph):
    state = run_task(graph, "what is your return policy?")
    assert state["status"] == "completed"
    assert "return" in state["response"].lower()


def test_empty_request_rejected_before_classify(graph):
    state = run_task(graph, "    ")
    assert state["status"] == "rejected"
    nodes = [e["node"] for e in state["trace"]]
    assert nodes == ["validate_request"]  # short-circuits before classify


def test_trace_accumulates_via_reducer(graph):
    # The reducer concatenates each node's events; a happy run has >= 4 nodes.
    state = run_task(graph, "Is the X200 in stock?")
    assert len(state["trace"]) >= 4


def test_thread_state_is_persisted(ctx):
    graph = build_graph(ctx)
    run_task(graph, "Is the X200 in stock?", thread_id="t-1")
    snapshot = graph.get_state({"configurable": {"thread_id": "t-1"}})
    assert snapshot.values["status"] == "completed"
    assert snapshot.values["thread_id"] == "t-1"
