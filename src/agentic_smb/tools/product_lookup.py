"""product_lookup — read-only catalogue price/stock lookup."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..retrieval.store import BusinessStore
from .base import Access, Tool, ToolResult


class ProductLookupArgs(BaseModel):
    query: str = Field(..., min_length=1, description="SKU, product id, or name.")


class ProductLookupTool(Tool):
    name = "product_lookup"
    description = "Look up a product's price and stock by SKU, id, or name (read-only)."
    access = Access.READ
    InputModel = ProductLookupArgs

    def __init__(self, store: BusinessStore) -> None:
        self.store = store

    def _run(self, args: ProductLookupArgs) -> ToolResult:  # type: ignore[override]
        product = self.store.find_product(args.query)
        if product is None:
            return ToolResult(ok=False, error=f"no product matched '{args.query}'")
        stock = product["stock"]
        availability = f"{stock} in stock" if stock > 0 else "out of stock"
        evidence = [
            f'{product["name"]} (SKU {product["sku"]}): {availability}, ${product["price"]:.2f}.'
        ]
        return ToolResult(ok=True, data=product, evidence=evidence)
