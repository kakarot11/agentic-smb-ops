"""FastAPI boundary (FR-01, FR-02).

    POST /tasks            run an enquiry; returns thread_id + structured result
    GET  /tasks/{thread_id} read back the persisted state + trace for a run

The graph is compiled once at import with a SQLite checkpointer, so GET can load
state saved by an earlier POST under the same thread_id (persistence/resume).
"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from ..agent import build_graph, new_thread_id, run_task, sqlite_checkpointer
from ..config import build_context

_ctx = build_context()
_graph = build_graph(_ctx, checkpointer=sqlite_checkpointer())

app = FastAPI(title="Agentic SMB Operations Platform", version="0.1.0")


class TaskIn(BaseModel):
    request: str = Field(..., min_length=1, description="Customer enquiry / task text.")
    thread_id: str | None = Field(default=None, description="Optional correlation id.")


class TaskOut(BaseModel):
    thread_id: str
    status: str | None
    intent: str | None
    response: str | None
    unresolved: list[str] = []


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "business": _ctx.business.name, "model": _ctx.model.name}


@app.post("/tasks", response_model=TaskOut)
def create_task(body: TaskIn) -> TaskOut:
    thread_id = body.thread_id or new_thread_id()
    state = run_task(_graph, body.request, thread_id=thread_id)
    return TaskOut(
        thread_id=thread_id,
        status=state.get("status"),
        intent=state.get("intent"),
        response=state.get("response"),
        unresolved=state.get("unresolved", []),
    )


@app.get("/tasks/{thread_id}")
def get_task(thread_id: str) -> dict:
    snapshot = _graph.get_state({"configurable": {"thread_id": thread_id}})
    if not snapshot or not snapshot.values:
        raise HTTPException(status_code=404, detail="unknown thread_id")
    values = snapshot.values
    return {
        "thread_id": thread_id,
        "status": values.get("status"),
        "intent": values.get("intent"),
        "response": values.get("response"),
        "evidence": values.get("evidence", []),
        "unresolved": values.get("unresolved", []),
        "trace": values.get("trace", []),
    }
