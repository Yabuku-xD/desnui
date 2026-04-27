"""desnUI - Unified MCP for UI components from shadcn/ui, coss/ui, and devl.dev."""

from .catalog import (
    SHADCN_COMPONENTS,
    COSS_COMPONENTS,
    DEVL_COMPONENTS,
    refresh,
    status,
)
from .dedup import build_dedup_catalog
from .server import main

__all__ = [
    "SHADCN_COMPONENTS",
    "COSS_COMPONENTS",
    "DEVL_COMPONENTS",
    "build_dedup_catalog",
    "refresh",
    "status",
    "main",
]
