"""Unit tests for the model adapter boundary and FakeModel."""
from __future__ import annotations

import pytest

from agentic_smb.models import FakeModel, get_model
from agentic_smb.models.base import ModelAdapter

INTENTS = ["product_availability", "order_status", "policy_question"]


def test_factory_defaults_to_fake():
    assert get_model().name == "fake"
    assert get_model("fake").name == "fake"


def test_factory_unknown_model_raises():
    with pytest.raises(ValueError):
        get_model("nope")


def test_fake_satisfies_protocol():
    assert isinstance(FakeModel(), ModelAdapter)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Is the X200 in stock?", "product_availability"),
        ("Where is my order O1002?", "order_status"),
        ("What is your return policy?", "policy_question"),
    ],
)
def test_classify_supported_intents(text, expected):
    result = FakeModel().classify_intent(text, INTENTS)
    assert result.intent == expected
    assert result.needs_clarification is False


def test_classify_ambiguous_asks_for_clarification():
    result = FakeModel().classify_intent("hello there", INTENTS)
    assert result.intent == "ambiguous"
    assert result.needs_clarification is True
    assert result.clarification


def test_classify_respects_enabled_intents():
    # order_status disabled -> an order query is NOT classified as order_status
    result = FakeModel().classify_intent("Where is my order O1002?", ["product_availability"])
    assert result.intent != "order_status"


def test_compose_is_grounded_and_declines_when_empty():
    model = FakeModel()
    assert "found" in model.compose_response("q", ["X200: 12 in stock"]).lower()
    assert "couldn't" in model.compose_response("q", []).lower()