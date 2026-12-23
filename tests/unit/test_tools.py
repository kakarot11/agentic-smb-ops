"""Unit tests for the typed tool boundary (validation + error normalization)."""
from __future__ import annotations

from agentic_smb.tools import Access, OrderLookupTool, ProductLookupTool


def test_product_lookup_happy(store):
    result = ProductLookupTool(store).run({"query": "X200"})
    assert result.ok is True
    assert result.evidence and "X200" in result.evidence[0]
    assert result.error is None


def test_product_lookup_not_found_is_controlled(store):
    result = ProductLookupTool(store).run({"query": "ZZZ9"})
    assert result.ok is False
    assert result.error and result.data is None  # no fabricated success


def test_product_lookup_rejects_empty_arg_at_boundary(store):
    result = ProductLookupTool(store).run({"query": ""})
    assert result.ok is False
    assert "invalid arguments" in result.error


def test_product_lookup_rejects_missing_arg(store):
    result = ProductLookupTool(store).run({})
    assert result.ok is False
    assert "invalid arguments" in result.error


def test_order_lookup_happy(store):
    result = OrderLookupTool(store).run({"order_id": "O1002"})
    assert result.ok is True
    assert "O1002" in result.evidence[0]


def test_order_lookup_not_found(store):
    assert OrderLookupTool(store).run({"order_id": "O9999"}).ok is False


def test_access_is_read_and_str_comparable():
    assert ProductLookupTool.access == Access.READ
    assert ProductLookupTool.access == "read"
    assert OrderLookupTool.access == Access.READ
