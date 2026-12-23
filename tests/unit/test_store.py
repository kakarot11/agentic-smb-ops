"""Unit tests for the deterministic BusinessStore lookups."""
from __future__ import annotations


def test_find_product_by_sku(store):
    assert store.find_product("X200")["id"] == "P001"


def test_find_product_by_name_substring(store):
    assert store.find_product("impeller")["sku"] == "IMP-X"


def test_find_product_in_sentence(store):
    # token fallback should still locate X200 inside a full question
    assert store.find_product("Is the X200 in stock?")["id"] == "P001"


def test_find_product_unknown_returns_none(store):
    assert store.find_product("ZZZ9") is None


def test_find_product_empty_returns_none(store):
    assert store.find_product("   ") is None


def test_get_order(store):
    assert store.get_order("o1002")["customer"] == "Devon Lane"  # case-insensitive


def test_get_order_unknown(store):
    assert store.get_order("O9999") is None


def test_search_policies_targeted(store):
    ids = {p["id"] for p in store.search_policies("what is your return policy?")}
    assert ids == {"returns"}


def test_search_policies_defaults_to_all(store):
    assert len(store.search_policies("tell me everything")) == len(store.policies)
