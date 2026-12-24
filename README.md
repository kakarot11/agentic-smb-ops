# Agentic SMB Operations Platform

A configurable operations agent for small/medium businesses. The first vertical slice automates
**enquiry-to-order coordination**: classify an incoming enquiry, retrieve business context via
typed read-only tools, and return a grounded, structured response — engineered as a reliable
software system, not a prompt demo.

The whole system runs and tests with **no live API calls** (a deterministic `FakeModel`), so a
reviewer can clone and run it offline. A free-tier Groq model drops in behind the same interface
when wanted.

## Milestone status

| Milestone | Scope | State |
|---|---|---|
| **M0** | Technical decision record, pinned deps | ✅ Done |
| **M1** | Deterministic vertical slice: graph, typed read-only tools, config, API/CLI, tests + CI | ✅ Done |
| **M2** | Harness & reliability: budgets, retry/backoff, idempotency, timed+redacted traces, policy engine, fault-injection suite | ✅ Done |
| M3 | Human approval interrupt, exact-action preview, approve/deny/expiry, resume, duplicate-side-effect protection | ⏳ Next |
| M4 | Full evaluation scenario set + metrics, prompt-injection/redaction tests, regression workflow | ⬜ Planned |
| M5 | Demo UI, architecture diagram, case study; wire the live Groq model | ⬜ Planned |

## Quickstart (clean clone)

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python scripts/seed_data.py        # regenerate synthetic fixtures (reproducible)
pytest -q                          # unit + integration + safety tests
smb-ops submit "Do you have the X200 pump in stock?"   # CLI demo
```

### Run the API

```bash
uvicorn agentic_smb.api.app:app --reload
# POST /tasks {"request": "..."}  -> runs an enquiry, returns a thread_id + result
# GET  /tasks/{thread_id}         -> reads persisted state + trace (SQLite checkpointer)
# GET  /health                    -> business + active model
```

## What it does

```
START → validate_request → classify_intent
          ├── ambiguous/unsupported → clarify_user → END
          └── supported → gather_context → compose_response → END
                           (read-only tools / policy lookup)
```

Every run returns a structured result (`status`, `intent`, grounded `response`, `unresolved`) and an
inspectable `trace` with per-step timing. The agent **never fabricates success**: a tool miss or
model failure yields a controlled `failed`/`partial` outcome, not an invented answer.

## Reliability (the harness)

Model and tool calls go through a per-run harness (`src/agentic_smb/harness/`) that provides:

- **Execution budgets** — caps on model calls, tool calls, graph steps, and wall-clock; exceeding a
  limit degrades the run to a controlled `partial` result instead of looping or crashing.
- **Bounded retries with backoff** — only *transient* failures are retried (transient vs. permanent
  error taxonomy); permanent errors and malformed model output fall back safely.
- **Idempotency + loop detection** — a side-effecting call keyed by an idempotency key runs once;
  repeated `(tool, args)` calls are detected.
- **Timed, redacted structured traces** — every event carries a timestamp and duration; secret-
  looking fields are masked before anything is recorded.
- **Deterministic policy engine** — authorization/approval decisions are config-driven, never made
  by the LLM.

## Layout

```
src/agentic_smb/
├── agent/        # LangGraph: state, nodes, graph assembly + run helpers
├── harness/      # budgets, tracing, policy engine, runtime (ModelRunner/ToolRunner)
├── models/       # ModelAdapter protocol, FakeModel (default), Groq stub, factory
├── tools/        # typed read-only tools (product/order) behind a validated boundary
├── retrieval/    # deterministic indexed store over synthetic data (no vector DB)
├── config/       # YAML business/policy loader -> AgentContext
├── api/          # FastAPI app
├── cli.py        # Typer CLI
└── errors.py     # shared error taxonomy
configs/          # demo_business.yaml, policies.yaml (business rules, separate from engine)
data/synthetic/   # seeded fixtures (scripts/seed_data.py)
tests/            # unit / integration / safety (fault injection)
docs/decisions/   # technical decision record
```

Business rules and data live in `configs/` and `data/synthetic/`, kept separate from engine code —
swap the YAML to reconfigure the agent for a different business without touching graph code.

## Model providers

The LLM sits behind a narrow `ModelAdapter` protocol. The default is a deterministic `FakeModel`
(free, reproducible, CI-friendly). A free-tier **Groq** adapter (`llama-3.3-70b-versatile`,
OpenAI-compatible) drops in behind the same interface via `.env` (`SMB_OPS_MODEL=groq`,
`GROQ_API_KEY=...`). Copy `.env.example` to `.env`; never commit the real `.env`.

## Testing

```bash
pytest -q                 # everything
pytest tests/safety -v    # fault-injection suite (timeouts, budgets, idempotency, redaction)
```

CI (`.github/workflows/ci.yml`) runs the suite on Python 3.11 and 3.12 on every push.
