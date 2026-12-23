# Agentic SMB Operations Platform

A configurable operations agent for small/medium businesses. The first vertical slice automates
**enquiry-to-order coordination**: classify an incoming enquiry, retrieve business context via
typed read-only tools, and return a grounded, structured response — engineered as a reliable
software system, not a prompt demo.

> Milestone 0 + 1 (deterministic vertical slice). Human approval, persistence, the evaluation
> suite, and the live model are later milestones. This slice runs and tests with **no live API
> calls** (deterministic `FakeModel`).

## Quickstart (clean clone)

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python scripts/seed_data.py        # regenerate synthetic fixtures
pytest                             # run unit + integration tests
smb-ops submit "Do you have the X200 pump in stock?"   # CLI demo
```

## Layout

See `04_SYSTEM_ARCHITECTURE.md` in the starter pack. Core code lives in `src/agentic_smb/`:
`agent/` (graph, state, nodes), `models/` (provider adapter + FakeModel), `tools/` (typed
read-only tools), `retrieval/`, `config/`. Business rules/data live in `configs/` and
`data/synthetic/`, kept separate from engine code.

## Model providers

The LLM sits behind a narrow `ModelAdapter` protocol. The default is a deterministic `FakeModel`
(free, reproducible, CI-friendly). A free-tier **Groq** adapter
(`llama-3.3-70b-versatile`, OpenAI-compatible) drops in behind the same interface via `.env`.
