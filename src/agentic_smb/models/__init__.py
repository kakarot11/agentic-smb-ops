"""Model-provider adapters.

Use the factory: `from agentic_smb.models import get_model`.
Selection is config/env-driven so node code never names a concrete provider.
"""
from __future__ import annotations

import os

from .base import IntentResult, ModelAdapter
from .fake import FakeModel

__all__ = ["IntentResult", "ModelAdapter", "FakeModel", "get_model"]


def get_model(name: str | None = None) -> ModelAdapter:
    """Return a ModelAdapter. Defaults to the deterministic FakeModel.

    `name` wins if given; otherwise SMB_OPS_MODEL env var; otherwise "fake".
    Groq is imported lazily so its httpx/key requirements never load in tests.
    """
    choice = (name or os.environ.get("SMB_OPS_MODEL") or "fake").lower()
    if choice == "fake":
        return FakeModel()
    if choice == "groq":
        from .groq import GroqModel  # lazy: avoid import/key cost unless selected

        return GroqModel()
    raise ValueError(f"Unknown model '{choice}'. Use 'fake' or 'groq'.")
