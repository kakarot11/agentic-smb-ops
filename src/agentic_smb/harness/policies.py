"""Deterministic policy engine — decisions independent of the LLM (NFR-05, 08_SECURITY).

Authorization must never depend on model output. These are pure set lookups over
config, so they are trivially unit-testable without an LLM.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # avoid an import cycle with config.loader at runtime
    from ..config.loader import PolicyConfig


class PolicyEngine:
    def __init__(self, policy: "PolicyConfig") -> None:
        self._auto = set(policy.auto_execute_intents)
        self._approval = set(policy.approval_required_actions)

    def auto_execute(self, intent: str) -> bool:
        """True if this intent's read-only work may run without human approval."""
        return intent in self._auto

    def requires_approval(self, action: str) -> bool:
        """True if this (consequential) action must be gated on human approval."""
        return action in self._approval
