"""Typer CLI — a local front door to the agent (FR-01).

    smb-ops submit "Is the X200 in stock?"
    smb-ops submit "Where is my order O1002?" --persist --thread-id demo-1
"""
from __future__ import annotations

import typer

from .agent import build_graph, run_task, sqlite_checkpointer
from .config import build_context

app = typer.Typer(help="Agentic SMB Operations Platform", no_args_is_help=True)


@app.callback()
def main() -> None:
    """Agentic SMB Operations Platform.

    A no-op group callback: it forces Typer to keep `submit` as an explicit
    subcommand instead of collapsing a single-command app into the root.
    """


@app.command()
def submit(
    request: str = typer.Argument(..., help="The customer enquiry / task text."),
    thread_id: str = typer.Option(None, "--thread-id", help="Correlation id; one is generated if omitted."),
    persist: bool = typer.Option(False, "--persist", help="Use the SQLite checkpointer (resumable)."),
) -> None:
    """Submit one enquiry and print the structured result + trace."""
    ctx = build_context()
    checkpointer = sqlite_checkpointer() if persist else None
    graph = build_graph(ctx, checkpointer=checkpointer)
    state = run_task(graph, request, thread_id=thread_id)

    typer.echo(f"thread_id : {state.get('thread_id')}")
    typer.echo(f"status    : {state.get('status')}")
    typer.echo(f"intent    : {state.get('intent')}")
    typer.echo(f"steps     : {state.get('steps')}")
    typer.echo(f"response  : {state.get('response')}")
    if state.get("unresolved"):
        typer.echo(f"unresolved: {state.get('unresolved')}")
    typer.echo("trace     :")
    for event in state.get("trace", []):
        typer.echo(f"  - {event}")


if __name__ == "__main__":
    app()
