"""Typed, permissioned business tools. Independent of LangGraph (unit-testable alone)."""

from .base import Access, Tool, ToolResult
from .order_lookup import OrderLookupTool
from .product_lookup import ProductLookupTool

# Registry: tool name -> class. The config loader instantiates only the tools a
# business enables (an allowlist), so the model can never reach a tool not listed.
TOOL_REGISTRY: dict[str, type[Tool]] = {
    ProductLookupTool.name: ProductLookupTool,
    OrderLookupTool.name: OrderLookupTool,
}

__all__ = [
    "Access",
    "Tool",
    "ToolResult",
    "ProductLookupTool",
    "OrderLookupTool",
    "TOOL_REGISTRY",
]
