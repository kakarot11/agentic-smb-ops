"""order_lookup — read-only order status lookup."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ..retrieval.store import BusinessStore
from .base import Access, Tool, ToolResult


class OrderLookupArgs(BaseModel):
    order_id: str = Field(..., min_length=1, description="Order id, e.g. O1002.")


class OrderLookupTool(Tool):
    name = "order_lookup"
    description = "Look up an order's status by order id (read-only)."
    access = Access.READ
    InputModel = OrderLookupArgs

    def __init__(self, store: BusinessStore) -> None:
        self.store = store

    def _run(self, args: OrderLookupArgs) -> ToolResult:  # type: ignore[override]
        order = self.store.get_order(args.order_id)
        if order is None:
            return ToolResult(ok=False, error=f"no order found with id '{args.order_id}'")
        evidence = [
            f'Order {order["id"]} for {order["customer"]}: {order["qty"]} x {order["product_id"]}, '
            f'status {order["status"]}, placed {order["placed_on"]}.'
        ]
        return ToolResult(ok=True, data=order, evidence=evidence)
