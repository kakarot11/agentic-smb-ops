"""Generate reproducible synthetic business fixtures (NFR-01).

Run:  python scripts/seed_data.py

Data is curated (not random), so it is inherently reproducible. A fixed RNG
seed assigns order dates deterministically to demonstrate the seeding pattern:
re-running always produces byte-identical files.
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_ROOT / "data" / "synthetic"

CATALOGUE = [
    {"id": "P001", "sku": "X200", "name": "X200 Submersible Pump",
     "category": "pumps", "price": 349.00, "stock": 12,
     "description": "0.75kW submersible pump, 200 L/min."},
    {"id": "P002", "sku": "X400", "name": "X400 Submersible Pump",
     "category": "pumps", "price": 589.00, "stock": 0,
     "description": "1.5kW submersible pump, 400 L/min."},
    {"id": "P003", "sku": "IMP-X", "name": "Impeller Kit (X-series)",
     "category": "spares", "price": 42.50, "stock": 40,
     "description": "Replacement impeller + seal for X-series pumps."},
    {"id": "P004", "sku": "PSW-25", "name": "Pressure Switch 2.5bar",
     "category": "spares", "price": 18.00, "stock": 7,
     "description": "Adjustable pressure switch, cut-in 2.5 bar."},
    {"id": "P005", "sku": "FIL-1", "name": "Inline Filter 1in",
     "category": "spares", "price": 9.99, "stock": 120,
     "description": "1-inch inline sediment filter."},
]

ORDERS_BASE = [
    {"id": "O1001", "customer": "Jane Cooper", "product_id": "P001", "qty": 1, "status": "shipped"},
    {"id": "O1002", "customer": "Devon Lane", "product_id": "P003", "qty": 2, "status": "processing"},
    {"id": "O1003", "customer": "Cody Fisher", "product_id": "P002", "qty": 1, "status": "backordered"},
    {"id": "O1004", "customer": "Jenny Wilson", "product_id": "P005", "qty": 10, "status": "delivered"},
]

POLICIES = [
    {"id": "returns", "title": "Returns policy",
     "text": "30-day returns on unused items in original packaging. "
             "Spare parts are non-returnable once installed."},
    {"id": "shipping", "title": "Shipping policy",
     "text": "Orders placed before 2pm ship the same business day. "
             "Standard delivery takes 2-4 business days."},
    {"id": "warranty", "title": "Warranty policy",
     "text": "Pumps carry a 24-month manufacturer warranty. Spare parts carry 6 months."},
]


def build_orders() -> list[dict]:
    rng = random.Random(SEED)
    start = date(2026, 11, 1)
    orders = []
    for o in ORDERS_BASE:
        placed = start + timedelta(days=rng.randint(0, 40))
        orders.append({**o, "placed_on": placed.isoformat()})
    return orders


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(PROJECT_ROOT)}")


def main() -> None:
    write_json(OUT_DIR / "catalogue.json", CATALOGUE)
    write_json(OUT_DIR / "orders.json", build_orders())
    write_json(OUT_DIR / "policies.json", POLICIES)
    print("done.")


if __name__ == "__main__":
    main()
