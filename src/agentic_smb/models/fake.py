"""Deterministic model for Milestone 1, tests and CI.

No network, no cost, fully reproducible. It mimics an LLM's classify/compose
behaviour with simple keyword rules so the whole graph runs offline.
"""
from __future__ import annotations

from .base import IntentResult

# Checked in this order; first match wins.
_ORDER_WORDS = ("order", "where is my", "tracking", "status of")
_POLICY_WORDS = ("return", "refund", "shipping", "deliver", "warranty", "guarantee")
_PRODUCT_WORDS = ("stock", "available", "availability", "price", "cost", "how much")


class FakeModel:
    """Scripted ModelAdapter — satisfies the ModelAdapter protocol structurally."""

    name = "fake"

    def classify_intent(self, request: str, supported_intents: list[str]) -> IntentResult:
        text = request.lower()

        def enabled(intent: str) -> bool:
            return intent in supported_intents

        if enabled("order_status") and any(w in text for w in _ORDER_WORDS):
            return IntentResult(intent="order_status", needs_clarification=False)
        if enabled("policy_question") and any(w in text for w in _POLICY_WORDS):
            return IntentResult(intent="policy_question", needs_clarification=False)
        if enabled("product_availability") and any(w in text for w in _PRODUCT_WORDS):
            return IntentResult(intent="product_availability", needs_clarification=False)

        return IntentResult(
            intent="ambiguous",
            needs_clarification=True,
            clarification=(
                "Could you clarify what you need — product availability/pricing, "
                "an order status, or a returns/shipping/warranty question?"
            ),
        )

    def compose_response(self, request: str, evidence: list[str]) -> str:
        if not evidence:
            return (
                "I couldn't find information to answer that confidently. "
                "A team member will follow up."
            )
        lines = "\n".join(f"- {e}" for e in evidence)
        return f"Here's what I found:\n{lines}"
