"""Model-provider boundary.

The rest of the system talks to the LLM ONLY through ModelAdapter. This keeps
provider-specific code in one place, lets tests run on a deterministic FakeModel
with zero cost or network (NFR-05, NFR-01), and ensures the model never makes
authorization decisions — it only classifies and drafts (08_SECURITY).
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field


class IntentResult(BaseModel):
    """Structured output of intent classification — validated, not free text."""

    intent: str = Field(..., description="Best-guess intent, or 'ambiguous'.")
    needs_clarification: bool = Field(..., description="True if we must ask the user.")
    clarification: str | None = Field(default=None, description="Question to ask when ambiguous.")


@runtime_checkable
class ModelAdapter(Protocol):
    """Narrow boundary around any LLM provider. A class is a ModelAdapter if it
    has these methods — no inheritance required (structural typing)."""

    name: str

    def classify_intent(self, request: str, supported_intents: list[str]) -> IntentResult:
        """Map a request to one supported intent, or flag ambiguity."""
        ...

    def compose_response(self, request: str, evidence: list[str]) -> str:
        """Draft a response grounded ONLY in the supplied evidence."""
        ...
