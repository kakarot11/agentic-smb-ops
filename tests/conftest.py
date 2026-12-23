"""Shared pytest fixtures. Everything runs on the deterministic FakeModel."""
from __future__ import annotations

import pytest

from agentic_smb.agent import build_graph
from agentic_smb.config import build_context
from agentic_smb.config.loader import AgentContext
from agentic_smb.models.fake import FakeModel


@pytest.fixture
def ctx() -> AgentContext:
    """A fully assembled context pinned to the FakeModel (no env dependence)."""
    return build_context(model=FakeModel())


@pytest.fixture
def store(ctx: AgentContext):
    return ctx.store


@pytest.fixture
def graph(ctx: AgentContext):
    """Compiled graph with the default in-memory checkpointer."""
    return build_graph(ctx)
