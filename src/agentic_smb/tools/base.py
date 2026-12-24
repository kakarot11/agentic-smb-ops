"""Tool contract.

Every tool declares a name, description, read/write access class, and a typed
input schema. The shared `run()` is a TEMPLATE METHOD: it validates arguments at
the boundary BEFORE execution (FR-05) and normalises ANY failure into a
controlled ToolResult — it never lets an exception become a fabricated success
(06_HARNESS failure-handling rule).

Tool is an ABC (we own the implementations and share behaviour), in contrast to
ModelAdapter which is a Protocol (we don't own LLM providers).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum

from pydantic import BaseModel, Field, ValidationError

from ..errors import TransientError


class Access(str, Enum):
    READ = "read"
    WRITE = "write"


class ToolResult(BaseModel):
    """Uniform result shape. `evidence` holds grounding snippets for the composer."""

    ok: bool
    data: dict | None = None
    evidence: list[str] = Field(default_factory=list)
    error: str | None = None


class Tool(ABC):
    name: str
    description: str
    access: Access
    InputModel: type[BaseModel]

    def run(self, raw_args: dict) -> ToolResult:
        # 1. Validate arguments at the boundary before ANY execution.
        try:
            args = self.InputModel.model_validate(raw_args)
        except ValidationError as exc:
            return ToolResult(ok=False, error=f"invalid arguments: {exc.errors(include_url=False)}")
        # 2. Execute; normalise any failure to a controlled result.
        try:
            return self._run(args)
        except TransientError:
            # Let the runtime decide whether to retry a transient failure.
            raise
        except Exception as exc:  # noqa: BLE001 - deliberate: normalise all tool failures
            return ToolResult(ok=False, error=f"tool '{self.name}' failed: {exc}")

    @abstractmethod
    def _run(self, args: BaseModel) -> ToolResult:
        """Subclass logic. Receives validated args; may raise — run() contains it."""
