"""Load business/policy YAML into validated config and assemble the AgentContext.

This is the seam that makes the engine reusable (FR-12, NFR-02): business rules,
enabled tools, and data locations live in config, not in graph/node code. Swap
the YAML and you reconfigure the agent for a different business.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import yaml
from pydantic import BaseModel, Field

from ..models import ModelAdapter, get_model
from ..retrieval.store import BusinessStore
from ..tools import TOOL_REGISTRY, Tool

if TYPE_CHECKING:
    from ..harness.policies import PolicyEngine

# src/agentic_smb/config/loader.py -> parents[3] == project root (agentic-smb-ops/)
PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_BUSINESS = "configs/demo_business.yaml"
DEFAULT_POLICY = "configs/policies.yaml"


# ---- Validated config shapes -------------------------------------------------

class ToolConfig(BaseModel):
    name: str
    access: str


class BusinessConfig(BaseModel):
    id: str
    name: str
    description: str = ""
    supported_intents: list[str]
    tools: list[ToolConfig]
    data: dict[str, str]


class Limits(BaseModel):
    max_graph_steps: int = 12
    max_tool_calls: int = 4
    max_model_calls: int = 4
    max_wall_clock_seconds: float = 30.0


class PolicyConfig(BaseModel):
    auto_execute_intents: list[str] = Field(default_factory=list)
    approval_required_actions: list[str] = Field(default_factory=list)
    limits: Limits = Field(default_factory=Limits)


# ---- Loaders -----------------------------------------------------------------

def _read_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_business_config(path: str | Path) -> BusinessConfig:
    raw = _read_yaml(Path(path))
    business = raw["business"]
    return BusinessConfig(
        id=business["id"],
        name=business["name"],
        description=business.get("description", ""),
        supported_intents=raw["supported_intents"],
        tools=raw["tools"],
        data=raw["data"],
    )


def load_policy_config(path: str | Path) -> PolicyConfig:
    return PolicyConfig(**_read_yaml(Path(path)))


# ---- Assembled runtime context ----------------------------------------------

@dataclass
class AgentContext:
    """Everything the graph nodes need, assembled once from config."""

    business: BusinessConfig
    policy: PolicyConfig
    store: BusinessStore
    tools: dict[str, Tool]
    model: ModelAdapter
    policy_engine: "PolicyEngine"

    @property
    def supported_intents(self) -> list[str]:
        return self.business.supported_intents


def build_tools(business: BusinessConfig, store: BusinessStore) -> dict[str, Tool]:
    """Instantiate ONLY the tools the business enables (allowlist)."""
    tools: dict[str, Tool] = {}
    for tc in business.tools:
        cls = TOOL_REGISTRY.get(tc.name)
        if cls is None:
            raise ValueError(f"config enables unknown tool '{tc.name}'")
        tools[tc.name] = cls(store)
    return tools


def build_context(
    business_path: str | Path = DEFAULT_BUSINESS,
    policy_path: str | Path = DEFAULT_POLICY,
    model: ModelAdapter | None = None,
    root: str | Path = PROJECT_ROOT,
) -> AgentContext:
    from ..harness.policies import PolicyEngine  # local import avoids import-order surprises

    root = Path(root)
    business = load_business_config(root / business_path)
    policy = load_policy_config(root / policy_path)
    store = BusinessStore.from_files(
        catalogue=root / business.data["catalogue"],
        orders=root / business.data["orders"],
        policies=root / business.data["policies"],
    )
    return AgentContext(
        business=business,
        policy=policy,
        store=store,
        tools=build_tools(business, store),
        model=model or get_model(),
        policy_engine=PolicyEngine(policy),
    )
