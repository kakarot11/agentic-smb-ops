"""BusinessStore — a simple indexed lookup over synthetic catalogue/orders/policies.

Deterministic, in-memory, dependency-free. The architecture doc defers a vector
database until retrieval scale justifies it; for the demo, exact/substring lookup
is sufficient and fully testable (FR-04).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

# Common words to ignore in the token-fallback product search.
_STOPWORDS = {
    "the", "you", "have", "does", "your", "this", "that", "with", "what",
    "there", "would", "could", "need", "please", "stock", "order", "many",
    "available", "price", "cost", "much", "about", "from", "when",
}

# Map policy keywords in a request to policy document ids.
_POLICY_TOPICS = {
    "return": "returns",
    "refund": "returns",
    "shipping": "shipping",
    "deliver": "shipping",
    "warranty": "warranty",
    "guarantee": "warranty",
}


@dataclass
class BusinessStore:
    catalogue: list[dict]
    orders: list[dict]
    policies: list[dict]

    @classmethod
    def from_dir(cls, data_dir: str | Path) -> "BusinessStore":
        d = Path(data_dir)
        return cls(
            catalogue=_load(d / "catalogue.json"),
            orders=_load(d / "orders.json"),
            policies=_load(d / "policies.json"),
        )

    @classmethod
    def from_files(cls, catalogue: Path, orders: Path, policies: Path) -> "BusinessStore":
        """Build from explicit file paths (as declared in business config)."""
        return cls(catalogue=_load(catalogue), orders=_load(orders), policies=_load(policies))

    def find_product(self, query: str) -> dict | None:
        q = query.strip().lower()
        if not q:
            return None
        # 1. exact SKU or id
        for p in self.catalogue:
            if q == p["sku"].lower() or q == p["id"].lower():
                return p
        # 2. name substring
        for p in self.catalogue:
            if q in p["name"].lower():
                return p
        # 3. any meaningful query token appears in name or SKU
        tokens = [t for t in q.split() if len(t) >= 4 and t not in _STOPWORDS]
        for p in self.catalogue:
            haystack = f'{p["name"]} {p["sku"]}'.lower()
            if any(tok in haystack for tok in tokens):
                return p
        return None

    def get_order(self, order_id: str) -> dict | None:
        oid = order_id.strip().lower()
        for o in self.orders:
            if o["id"].lower() == oid:
                return o
        return None

    def search_policies(self, query: str) -> list[dict]:
        q = query.lower()
        wanted = {topic for kw, topic in _POLICY_TOPICS.items() if kw in q}
        if not wanted:
            return list(self.policies)
        return [p for p in self.policies if p["id"] in wanted]


def _load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))
