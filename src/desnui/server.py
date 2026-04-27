"""
desnUI MCP Server
------------------
Unified MCP server aggregating UI components from shadcn/ui, coss/ui, and devl.dev.

Provides search, list, view, examples, and install-command tools across all three sources
with automatic deduplication (v2, v3 naming for shared component names).
"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any, Optional

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from .catalog import SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS
from .dedup import build_dedup_catalog

# Build the unified catalog at startup
_catalog: dict[str, dict[str, Any]] = build_dedup_catalog(
    SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS
)

# Flattened list for searching
_catalog_list: list[dict[str, Any]] = list(_catalog.values())

# Categories with counts
_categories: dict[str, list[dict[str, Any]]] = {}
for comp in _catalog_list:
    cat = comp.get("category", "other")
    _categories.setdefault(cat, []).append(comp)

_SOURCE_LABELS = {
    "shadcn": "shadcn/ui",
    "coss": "coss/ui",
    "devl": "devl.dev",
}

_CATEGORY_DESCRIPTIONS = {
    "action": "Buttons and action triggers",
    "layout": "Structural layout components",
    "input": "Form inputs and selection controls",
    "form": "Form validation and field wrappers",
    "display": "Content display and data presentation",
    "navigation": "Navigation menus, tabs, sidebars",
    "overlay": "Modals, dialogs, popovers, tooltips",
    "feedback": "Alerts, toasts, progress, skeleton",
    "auth": "Login, signup, onboarding flows",
    "dashboard": "Dashboard and analytics layouts",
    "table": "Data tables and lists",
    "chart": "Charts and data visualization",
    "filter": "Filter and search toolbars",
    "empty-state": "Zero-data and empty states",
    "settings": "Settings and configuration pages",
    "card": "Card components and tiles",
    "modal": "Modal dialogs",
    "calendar": "Calendar and date picker components",
    "pricing": "Pricing pages and tables",
    "profile": "User profile components",
    "timeline": "Timeline and activity feeds",
    "toast": "Toast notifications and banners",
    "tour": "Onboarding tours and coachmarks",
    "thread": "Comments and discussion threads",
    "utility": "Utility and helper components",
}

server = Server("desnui")


def _fuzzy_match(query: str, text: str) -> float:
    """Simple fuzzy match score (0-1)."""
    query = query.lower()
    text = text.lower()
    if query == text:
        return 1.0
    if query in text:
        return 0.8
    # Check if all query chars appear in order
    qi = 0
    for ch in text:
        if qi < len(query) and ch == query[qi]:
            qi += 1
    if qi == len(query):
        return 0.5
    # Word prefix match
    for word in text.split("-"):
        if word.startswith(query):
            return 0.4
    return 0.0


def _search_components(
    query: str,
    sources: Optional[list[str]] = None,
    categories: Optional[list[str]] = None,
    registries: Optional[list[str]] = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Search unified catalog with filters."""
    results = []
    
    for comp in _catalog_list:
        if sources and comp["source"] not in sources:
            continue
        if categories and comp.get("category") not in categories:
            continue
        if registries and comp.get("registry") not in registries:
            continue

        # Score by name, description, category
        name_score = _fuzzy_match(query, comp["name"])
        desc_score = _fuzzy_match(query, comp.get("description", ""))
        cat_score = _fuzzy_match(query, comp.get("category", ""))
        source_score = _fuzzy_match(query, comp.get("source", ""))

        score = max(name_score * 3, desc_score * 1.5, cat_score, source_score)
        if score > 0.0 or not query:
            results.append((score, comp))

    results.sort(key=lambda x: x[0], reverse=True)
    
    total = len(results)
    page = [r[1] for r in results[offset:offset + limit]]
    return page, total


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="desnui_search",
            description="Search across all desnUI sources (shadcn, coss, devl) using fuzzy matching. Returns deduplicated results with source labels.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query string for fuzzy matching against names, descriptions, and categories.",
                    },
                    "sources": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["shadcn", "coss", "devl"]},
                        "description": "Optional filter by source(s). Defaults to all sources.",
                    },
                    "categories": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional filter by category (e.g., 'overlay', 'input', 'auth', 'dashboard').",
                    },
                    "limit": {
                        "type": "number",
                        "description": "Maximum results to return. Default: 20.",
                    },
                    "offset": {
                        "type": "number",
                        "description": "Number of results to skip for pagination. Default: 0.",
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="desnui_list",
            description="List all components in the unified desnUI catalog with optional filters by source, category, or registry type.",
            inputSchema={
                "type": "object",
                "properties": {
                    "sources": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["shadcn", "coss", "devl"]},
                        "description": "Optional filter by source.",
                    },
                    "categories": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional filter by category.",
                    },
                    "registries": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["ui", "block", "example", "hook", "theme", "lib", "internal"]},
                        "description": "Optional filter by registry type (for shadcn items).",
                    },
                    "limit": {
                        "type": "number",
                        "description": "Max items per page. Default: 50.",
                    },
                    "offset": {
                        "type": "number",
                        "description": "Items to skip. Default: 0.",
                    },
                },
            },
        ),
        Tool(
            name="desnui_view",
            description="View detailed information about a specific component: description, source, URL, dependencies, and versioning info if duplicated across sources.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Component name (use the deduplicated name, e.g., 'button' for shadcn, 'button-v2' for coss). Use desnui_resolve to find all versions.",
                    },
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="desnui_resolve",
            description="Show all versions of a component across sources. If a component name exists in multiple sources, returns all alternatives (e.g., button = shadcn, button-v2 = coss, button-v3 = devl).",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Any version name (e.g., 'button', 'button-v2') or canonical name to resolve all versions.",
                    },
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="desnui_get_add_command",
            description="Get the CLI command to add/install a component to your project. For shadcn: 'npx shadcn add @shadcn/button'. For coss: 'npx shadcn add @coss/dialog'. For devl: provides the source URL for copy-paste.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Component name to get install command for.",
                    },
                    "source": {
                        "type": "string",
                        "enum": ["shadcn", "coss", "devl"],
                        "description": "Which source to get the command for. If omitted and the name is unambiguous, uses that source. Required if ambiguous.",
                    },
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="desnui_info",
            description="Get catalog statistics: total components, counts per source, available categories, and deduplication summary.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    if name == "desnui_search":
        query = arguments.get("query", "")
        sources = arguments.get("sources")
        categories = arguments.get("categories")
        limit = int(arguments.get("limit", 20))
        offset = int(arguments.get("offset", 0))

        results, total = _search_components(
            query, sources=sources, categories=categories, limit=limit, offset=offset
        )

        lines = [f"Found {total} results for \"{query}\""]
        if sources:
            lines.append(f"Sources: {', '.join(sources)}")
        if categories:
            lines.append(f"Categories: {', '.join(categories)}")
        lines.append(f"Showing {len(results)} of {total}:\n")

        for comp in results:
            src_label = _SOURCE_LABELS.get(comp["source"], comp["source"])
            wip = " [WIP]" if "WIP" in str(comp.get("description", "")) else ""
            lines.append(
                f"  {comp['name']} ({src_label})"
                f"  ── {comp.get('description', '')}{wip}"
            )
            if comp.get("url"):
                lines.append(f"       {comp['url']}")

        return [TextContent(type="text", text="\n".join(lines))]

    elif name == "desnui_list":
        sources = arguments.get("sources")
        categories = arguments.get("categories")
        registries = arguments.get("registries")
        limit = int(arguments.get("limit", 50))
        offset = int(arguments.get("offset", 0))

        results, total = _search_components(
            "", sources=sources, categories=categories, registries=registries,
            limit=limit, offset=offset
        )

        lines = [f"Components in catalog: {total} matching"]
        if sources:
            lines.append(f"Sources: {', '.join(sources)}")
        if categories:
            lines.append(f"Categories: {', '.join(categories)}")
        lines.append(f"Showing {len(results)} (offset {offset}):\n")

        for comp in results:
            src_label = _SOURCE_LABELS.get(comp["source"], comp["source"])
            reg = comp.get("registry", "")
            reg_str = f"[{reg}] " if reg else ""
            lines.append(
                f"  {comp['name']} ({src_label}) {reg_str}· {comp.get('category', 'other')}"
            )

        return [TextContent(type="text", text="\n".join(lines))]

    elif name == "desnui_view":
        comp_name = arguments["name"]
        
        # Try exact match first
        if comp_name in _catalog:
            comp = _catalog[comp_name]
        else:
            # Try canonical match
            canonical = _catalog_list[0]["name"]  # dummy
            for c in _catalog_list:
                if c.get("canonical") == comp_name or c.get("source_name") == comp_name:
                    comp = c
                    break
            else:
                return [TextContent(
                    type="text",
                    text=f"Component '{comp_name}' not found in catalog. Use desnui_search or desnui_list to browse available components."
                )]

        src_label = _SOURCE_LABELS.get(comp["source"], comp["source"])
        lines = [
            f"## {comp['name']}",
            f"",
            f"**Source:** {src_label}",
            f"**Category:** {comp.get('category', 'other')}",
            f"**Description:** {comp.get('description', 'N/A')}",
        ]

        if comp.get("canonical"):
            lines.append(f"**Canonical name:** {comp['canonical']}")

        if comp.get("registry"):
            lines.append(f"**Registry:** {comp['registry']}")

        if comp.get("deps"):
            lines.append(f"**Dependencies:** {', '.join(comp['deps'])}")

        if comp.get("url"):
            lines.append(f"**URL:** {comp['url']}")

        # Show all versions if this component is part of a cross-source group
        versions: list[dict] = comp.get("versions", [])
        if len(versions) > 1:
            lines.append(f"")
            lines.append(f"**All versions across sources:**")
            source_order = {"shadcn": 0, "coss": 1, "devl": 2}
            for vinfo in sorted(versions, key=lambda v: source_order.get(v["source"], 99)):
                s_label = _SOURCE_LABELS.get(vinfo["source"], vinfo["source"])
                lines.append(f"  - `{vinfo['versioned_name']}` → {s_label} (`{vinfo['source_name']}`)")

        return [TextContent(type="text", text="\n".join(lines))]

    elif name == "desnui_resolve":
        query = arguments["name"]
        
        # Find the component
        comp = _catalog.get(query)
        if not comp:
            # Try by canonical
            for c in _catalog_list:
                if c.get("canonical") == query or c.get("source_name") == query:
                    comp = c
                    break
        
        if not comp:
            return [TextContent(
                type="text",
                text=f"No component matching '{query}' found. Use desnui_search to find components."
            )]

        canonical = comp.get("canonical", comp["name"])
        versions: list[dict] = comp.get("versions", [])

        if len(versions) <= 1:
            src_label = _SOURCE_LABELS.get(comp["source"], comp["source"])
            return [TextContent(
                type="text",
                text=f"**{comp['name']}** ({src_label}) — This component is unique to {src_label} (no cross-source duplicates)."
            )]

        lines = [f"## Resolution for '{canonical}'", f""]
        lines.append(f"This component exists in {len(versions)} sources:")
        lines.append("")

        # Sort by source priority
        source_order = {"shadcn": 0, "coss": 1, "devl": 2}
        for vinfo in sorted(versions, key=lambda v: source_order.get(v["source"], 99)):
            s_label = _SOURCE_LABELS.get(vinfo["source"], vinfo["source"])
            lines.append(f"  `{vinfo['versioned_name']}` — **{s_label}** (`{vinfo['source_name']}`)")

        lines.append("")
        lines.append("Use these names with `desnui_view` or `desnui_get_add_command`.")

        return [TextContent(type="text", text="\n".join(lines))]

    elif name == "desnui_get_add_command":
        comp_name = arguments["name"]
        source = arguments.get("source")

        # Find the component
        comp = _catalog.get(comp_name)
        
        if not comp:
            # Try searching
            results, _ = _search_components(comp_name, limit=5)
            if results:
                comp = results[0]
            else:
                return [TextContent(
                    type="text",
                    text=f"Component '{comp_name}' not found. Use desnui_search to find it."
                )]

        comp_source = comp["source"]
        source_name = comp.get("source_name", comp["name"])

        if comp_source == "shadcn":
            reg = comp.get("registry", "ui")
            if reg == "ui":
                cmd = f"npx shadcn@latest add {source_name}"
            else:
                cmd = f"npx shadcn@latest add @shadcn/{source_name}"
            
            lines = [
                f"## Install: {comp['name']} (shadcn/ui)",
                f"",
                f"```bash",
                f"{cmd}",
                f"```",
                f"",
                f"Also available via MCP: `shadcn_get_add_command_for_items` with `[\"@shadcn/{source_name}\"]`.",
            ]

        elif comp_source == "coss":
            cmd = f"npx shadcn@latest add @coss/{source_name}"
            init_cmd = f"npx shadcn@latest init @coss/style"
            
            lines = [
                f"## Install: {comp['name']} (coss/ui)",
                f"",
                f"**Single component:**",
                f"```bash",
                f"{cmd}",
                f"```",
                f"",
                f"**New project (includes theme + fonts):**",
                f"```bash",
                f"{init_cmd}",
                f"```",
                f"",
                f"**All primitives at once:**",
                f"```bash",
                f"npx shadcn@latest add @coss/ui",
                f"```",
            ]

        elif comp_source == "devl":
            url = comp.get("url", f"https://www.devl.dev/c/{comp.get('category', 'layout')}/{source_name}")
            lines = [
                f"## Install: {comp['name']} (devl.dev)",
                f"",
                f"devl.dev components are copy-paste compositions built on coss-ui.",
                f"Visit the URL below to copy the source code:",
                f"",
                f"  {url}",
                f"",
                f"**Prerequisites:** These components require coss-ui primitives.",
                f"Install coss base first: `npx shadcn@latest add @coss/ui`",
            ]

        return [TextContent(type="text", text="\n".join(lines))]

    elif name == "desnui_info":
        # Counts
        shadcn_count = sum(1 for c in _catalog_list if c["source"] == "shadcn")
        coss_count = sum(1 for c in _catalog_list if c["source"] == "coss")
        devl_count = sum(1 for c in _catalog_list if c["source"] == "devl")
        total = len(_catalog_list)

        # Dedup groups (components that exist in 2+ sources)
        dedup_groups: dict[str, list[dict[str, Any]]] = {}
        for c in _catalog_list:
            canonical = c.get("canonical", c["name"])
            dedup_groups.setdefault(canonical, []).append(c)
        multi_source = {k: v for k, v in dedup_groups.items() if len(v) > 1}

        # Categories
        cat_counts = {}
        for c in _catalog_list:
            cat = c.get("category", "other")
            cat_counts[cat] = cat_counts.get(cat, 0) + 1

        lines = [
            f"# desnUI Catalog Statistics",
            f"",
            f"**Total components:** {total}",
            f"",
            f"| Source | Count |",
            f"|--------|-------|",
            f"| shadcn/ui | {shadcn_count} |",
            f"| coss/ui | {coss_count} |",
            f"| devl.dev | {devl_count} |",
            f"",
            f"**Cross-source duplicates:** {len(multi_source)} names exist in 2+ sources",
            f"",
            f"## Categories",
            f"",
            f"| Category | Count | Description |",
            f"|----------|-------|-------------|",
        ]

        for cat, count in sorted(cat_counts.items(), key=lambda x: x[1], reverse=True):
            desc = _CATEGORY_DESCRIPTIONS.get(cat, "")
            lines.append(f"| {cat} | {count} | {desc} |")

        if multi_source:
            lines.append(f"")
            lines.append(f"## Duplicated Components ({len(multi_source)} groups)")
            for canonical, comps in sorted(multi_source.items()):
                names = ", ".join(
                    f"{c['name']} ({c['source']})" for c in comps
                )
                lines.append(f"  - `{canonical}`: {names}")

        return [TextContent(type="text", text="\n".join(lines))]

    else:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]


def main():
    """Entry point for the MCP server."""
    import sys

    async def run():
        async with stdio_server() as (read_stream, write_stream):
            await server.run(
                read_stream,
                write_stream,
                server.create_initialization_options(),
            )

    asyncio.run(run())


if __name__ == "__main__":
    main()
