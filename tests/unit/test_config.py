"""Unit tests for config loading and the tool allowlist."""
from __future__ import annotations

import pytest

from agentic_smb.config.loader import BusinessConfig, build_tools


def test_build_context_assembles_expected_pieces(ctx):
    assert ctx.business.name == "Acme Pumps & Spares"
    assert ctx.supported_intents == [
        "product_availability",
        "order_status",
        "policy_question",
    ]
    assert set(ctx.tools) == {"product_lookup", "order_lookup"}  # only allowlisted
    assert ctx.model.name == "fake"
    assert ctx.policy.limits.max_graph_steps == 12


def test_build_tools_rejects_unknown_tool(ctx):
    bad = BusinessConfig(
        id="x",
        name="x",
        supported_intents=[],
        tools=[{"name": "definitely_not_a_tool", "access": "read"}],
        data={},
    )
    with pytest.raises(ValueError):
        build_tools(bad, ctx.store)
