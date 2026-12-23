# 0001 — Technical Decision Record (Milestone 0)

**Status:** Accepted · **Date:** 2026-12-23 · **Scope:** Milestone 0 + 1 vertical slice

This record answers the eight questions required before coding (`02_RESEARCH_BRIEF.md` §"Required
output before coding"). Each decision states a reason, a test strategy, and a known trade-off, per
the roadmap's Milestone 0 exit criteria.

## Pinned versions (resolved 2026-12-23, Python 3.14.7)

| Package | Version |
|---|---|
| langgraph | 1.3.6 |
| langgraph-checkpoint | 4.4.2 |
| langgraph-checkpoint-sqlite | 3.2.0 |
| langchain-core | 1.9.6 |
| pydantic | 2.14.4 |
| fastapi | 0.168.4 |
| uvicorn | 0.58.0 |
| typer | 0.29.5 |
| httpx | 0.29.0 |
| pyyaml | 6.0.5 |
| pytest | 9.2.0 |
| pytest-asyncio | 1.5.0 |

We are on **LangGraph 1.x**, not the 0.2-era tutorials. The core `StateGraph` API
(`add_node`, `add_edge`, `add_conditional_edges`, `compile(checkpointer=...)`, `START`/`END`) and
`langgraph.checkpoint.sqlite.SqliteSaver` are the surfaces we rely on. Exact import paths are
asserted empirically by the integration test; if a 1.x path differs, the test fails loudly rather
than drifting silently.

## 1. Why LangGraph for this use case?
Reason: the workflow is a small, inspectable **state machine** with conditional routing
(supported vs. ambiguous), a point that must later **pause for human approval** and **resume**
(Milestone 3), and a need to persist/checkpoint state. LangGraph gives exactly these primitives
(typed state, conditional edges, checkpointer, interrupts) without us hand-rolling a resumable
executor.
Test strategy: integration test builds the real graph and asserts routing + final state.
Trade-off: a dependency and its 1.x API churn; mitigated by pinning and empirical API assertions.

## 2. Which orchestration features are actually needed in the MVP?
In: `StateGraph` with typed state, linear nodes, **one** conditional edge (supported vs.
clarify), the SQLite checkpointer (so thread-id resume is ready for later milestones).
Deferred: interrupts/approval (M3), subgraphs, multi-agent, streaming. Reason: add orchestration
only when a measured requirement justifies it (first-build principle).

## 3. What does the harness own vs. the graph?
- **Graph:** topology, state transitions, routing, (later) pause/resume.
- **Harness (M1 subset):** the `ModelAdapter` boundary + structured-output validation, the typed
  tool boundary (schema + read/write + permission checks **outside the model**), and request
  validation. Budgets, retries, loop detection, and full tracing are Milestone 2.
Reason: keep authorization and validation deterministic and independent of the LLM (`08`).

## 4. Which tools are read-only and which are approval-gated?
- **Read-only (M1):** `product_lookup` (catalogue + policy), `order_lookup` (order/inventory
  against synthetic data). Execute automatically.
- **Approval-gated (deferred to M3):** a mock `send/update` write tool. Not built in M1.
Every tool declares name, input/output schema, read/write class, required permission.

## 5. What state must persist across interruption/restart?
request id + thread id, normalized request, classified intent, retrieved record ids + compact
evidence, tool status/result reference, step/retry counters, final response + unresolved
questions. **Never:** secrets, raw documents, personal data beyond need, or chain-of-thought.
Backend: LangGraph **SQLite checkpointer** (local file). Reason: resume/audit ready with zero
infra; trade-off: single-node/local only — fine for the demo.

## 6. Which evaluation set will measure task success (M1 subset)?
Three deterministic scenarios on the `FakeModel` map to `03` acceptance criteria:
1. **Happy path** — supported enquiry → grounded structured response.
2. **Clarification** — missing/ambiguous info → `clarify_user`.
3. **Tool failure** — controlled error, never fabricated success.
The full 14-scenario set + metrics report is Milestone 4.

## 7. Which security controls are mandatory before the demo?
Server-side authorization independent of the LLM; input/output schema validation at boundaries;
`.env` never committed; synthetic fixtures only; safe error messages that don't leak internals.
(Approval-binding, redaction tests, injection tests arrive with their milestones.)

## 8. What will be deliberately deferred?
Human approval + resume (M3), execution budgets/retries/loop detection + full tracing (M2),
evaluation suite + injection/redaction tests (M4), demo UI + case study (M5), and all roadmap
"deferred until justified" items (multi-agent, persistent memory, vector DB, fine-tuning, real
integrations, multi-tenancy). The live Groq model is stubbed behind the adapter but not wired in
M1. **Interview-preparation material is explicitly out of scope for this codebase.**
