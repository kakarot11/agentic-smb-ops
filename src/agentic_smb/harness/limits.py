"""Per-run execution budgets and loop detection (06_HARNESS execution control).

A Budget is created ONCE PER RUN (never shared across requests) because its
counters are mutable run state. charge_*() raise BudgetExhausted the moment a
configured ceiling is crossed, so a runaway agent stops safely with a partial
result instead of looping or burning cost.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from ..errors import BudgetExhausted


@dataclass
class Budget:
    # ceilings
    max_model_calls: int = 4
    max_tool_calls: int = 4
    max_graph_steps: int = 12
    max_wall_clock_seconds: float = 30.0

    # live counters
    model_calls: int = 0
    tool_calls: int = 0
    graph_steps: int = 0
    _start: float = field(default_factory=time.monotonic)
    _tool_signatures: dict[str, int] = field(default_factory=dict)

    @classmethod
    def from_limits(cls, limits) -> "Budget":
        """Build from a PolicyConfig.Limits (duck-typed to avoid an import cycle)."""
        return cls(
            max_model_calls=limits.max_model_calls,
            max_tool_calls=limits.max_tool_calls,
            max_graph_steps=limits.max_graph_steps,
            max_wall_clock_seconds=getattr(limits, "max_wall_clock_seconds", 30.0),
        )

    def charge_model(self) -> None:
        self.model_calls += 1
        if self.model_calls > self.max_model_calls:
            raise BudgetExhausted("model_calls")
        self.check_time()

    def charge_tool(self) -> None:
        self.tool_calls += 1
        if self.tool_calls > self.max_tool_calls:
            raise BudgetExhausted("tool_calls")
        self.check_time()

    def charge_step(self) -> None:
        self.graph_steps += 1
        if self.graph_steps > self.max_graph_steps:
            raise BudgetExhausted("graph_steps")
        self.check_time()

    def check_time(self) -> None:
        if (time.monotonic() - self._start) > self.max_wall_clock_seconds:
            raise BudgetExhausted("wall_clock")

    def note_tool_signature(self, signature: str) -> int:
        """Record a (tool,args) signature; return how many times it has been seen.

        A count > 1 means the agent is repeating itself — the hook for loop
        detection / duplicate-call protection.
        """
        self._tool_signatures[signature] = self._tool_signatures.get(signature, 0) + 1
        return self._tool_signatures[signature]
