"""Graph state — the single typed object threaded through every node.

Store ONLY what is needed to resume and audit (05_AGENT design): ids, the
normalized request, intent, compact evidence, status, response, counters, and a
trace. No secrets, no raw documents, no chain-of-thought.

`trace` uses a reducer (operator.add) so each node's events ACCUMULATE instead of
overwriting. Scalar fields use the default reducer: last write wins.
"""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict


class AgentState(TypedDict, total=False):
    # identity / correlation
    request_id: str
    thread_id: str

    # request + classification
    request: str
    intent: str
    needs_clarification: bool
    clarification: str | None

    # evidence + outcome
    evidence: list[str]
    status: str                 # received | classified | clarify | completed | failed | rejected
    response: str | None
    unresolved: list[str]
    error: str | None

    # bookkeeping
    steps: int
    trace: Annotated[list[dict], operator.add]   # reducer: accumulate events
