"""
desnUI MCP Server
------------------
Unified MCP server aggregating UI components from shadcn/ui, coss/ui, and devl.dev.

Catalog is loaded dynamically:
  - At import: from on-disk cache or bundled snapshot (no network).
  - In background after startup: live refresh from the three upstream APIs.
  - On demand: via the `desnui_refresh` tool.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any, Optional

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from . import catalog as _cat
from .dedup import build_dedup_catalog

_SOURCE_LABELS = {
    "shadcn": "shadcn/ui",
    "coss":   "coss/ui",
    "devl":   "devl.dev",
}

# In-memory derived state. Rebuilt whenever the underlying catalog changes.
_unified: dict[str, dict[str, Any]] = {}
_unified_list: list[dict[str, Any]] = []
_lock = threading.Lock()


def _rebuild_unified() -> None:
    global _unified, _unified_list
    with _lock:
        _unified = build_dedup_catalog(
            _cat.SHADCN_COMPONENTS, _cat.COSS_COMPONENTS, _cat.DEVL_COMPONENTS
        )
        _unified_list = list(_unified.values())


def _category_counts() -> dict[str, int]:
    counts: dict[str, int] = {}
    for c in _unified_list:
        counts[c.get("category", "other")] = counts.get(c.get("category", "other"), 0) + 1
    return counts


_rebuild_unified()


def _fuzzy_match(query: str, text: str) -> float:
    """Simple fuzzy match score (0-1)."""
    query = query.lower()
    text  = text.lower()
    if query == text:
        return 1.0
    if query in text:
        return 0.8
    qi = 0
    for ch in text:
        if qi < len(query) and ch == query[qi]:
            qi += 1
    if qi == len(query):
        return 0.5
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
    results = []
    for comp in _unified_list:
        if sources and comp["source"] not in sources:
            continue
        if categories and comp.get("category") not in categories:
            continue
        if registries and comp.get("registry") not in registries:
            continue

        name_score   = _fuzzy_match(query, comp["name"])
        desc_score   = _fuzzy_match(query, comp.get("description", ""))
        cat_score    = _fuzzy_match(query, comp.get("category", ""))
        source_score = _fuzzy_match(query, comp.get("source", ""))
        score = max(name_score * 3, desc_score * 1.5, cat_score, source_score)
        if score > 0.0 or not query:
            results.append((score, comp))

    results.sort(key=lambda x: x[0], reverse=True)
    total = len(results)
    page = [r[1] for r in results[offset:offset + limit]]
    return page, total


# ---------------------------------------------------------------------------
# MCP server setup
# ---------------------------------------------------------------------------

server = Server("desnui")


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="desnui_search",
            description="Search across all desnUI sources (shadcn, coss, devl) using fuzzy matching. Returns deduplicated results with source labels.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query string."},
                    "sources": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["shadcn", "coss", "devl"]},
                        "description": "Optional filter by source(s).",
                    },
                    "categories": {
                        "type": "array", "items": {"type": "string"},
                        "description": "Optional filter by category.",
                    },
                    "limit":  {"type": "number", "description": "Max results. Default 20."},
                    "offset": {"type": "number", "description": "Skip count. Default 0."},
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="desnui_list",
            description="List all components in the unified catalog with optional filters.",
            inputSchema={
                "type": "object",
                "properties": {
                    "sources":    {"type": "array", "items": {"type": "string", "enum": ["shadcn", "coss", "devl"]}},
                    "categories": {"type": "array", "items": {"type": "string"}},
                    "registries": {"type": "array", "items": {"type": "string"}},
                    "limit":  {"type": "number", "description": "Max items per page. Default 50."},
                    "offset": {"type": "number", "description": "Items to skip. Default 0."},
                },
            },
        ),
        Tool(
            name="desnui_view",
            description="View detailed info about a specific component.",
            inputSchema={
                "type": "object",
                "properties": {"name": {"type": "string", "description": "Component name (use the deduplicated form, e.g. button or button-v2)."}},
                "required": ["name"],
            },
        ),
        Tool(
            name="desnui_resolve",
            description="Show all versions of a component across sources.",
            inputSchema={
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        ),
        Tool(
            name="desnui_get_add_command",
            description="Get the CLI command to install a component from its source.",
            inputSchema={
                "type": "object",
                "properties": {
                    "name":   {"type": "string"},
                    "source": {"type": "string", "enum": ["shadcn", "coss", "devl"]},
                },
                "required": ["name"],
            },
        ),
        Tool(
            name="desnui_info",
            description="Catalog statistics: counts per source, categories, dedup summary, and freshness info.",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="desnui_refresh",
            description="Force a live refresh of the catalog from all three upstream sources. Returns updated counts and any per-source errors.",
            inputSchema={
                "type": "object",
                "properties": {"force": {"type": "boolean", "description": "Bypass cache TTL. Default true."}},
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    if name == "desnui_search":
        return _tool_search(arguments)
    elif name == "desnui_list":
        return _tool_list(arguments)
    elif name == "desnui_view":
        return _tool_view(arguments)
    elif name == "desnui_resolve":
        return _tool_resolve(arguments)
    elif name == "desnui_get_add_command":
        return _tool_get_add_command(arguments)
    elif name == "desnui_info":
        return _tool_info(arguments)
    elif name == "desnui_refresh":
        return await _tool_refresh(arguments)
    else:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]


def _tool_search(arguments: dict[str, Any]) -> list[TextContent]:
    query      = arguments.get("query", "")
    sources    = arguments.get("sources")
    categories = arguments.get("categories")
    limit      = int(arguments.get("limit", 20))
    offset     = int(arguments.get("offset", 0))

    results, total = _search_components(
        query, sources=sources, categories=categories, limit=limit, offset=offset
    )

    lines = [f'Found {total} results for "{query}"']
    if sources:    lines.append(f"Sources: {', '.join(sources)}")
    if categories: lines.append(f"Categories: {', '.join(categories)}")
    lines.append(f"Showing {len(results)} of {total}:\n")

    for comp in results:
        src_label = _SOURCE_LABELS.get(comp["source"], comp["source"])
        lines.append(f"  {comp['name']} ({src_label})  ── {comp.get('description', '')}")
        if comp.get("url"):
            lines.append(f"       {comp['url']}")

    return [TextContent(type="text", text="\n".join(lines))]


def _tool_list(arguments: dict[str, Any]) -> list[TextContent]:
    sources    = arguments.get("sources")
    categories = arguments.get("categories")
    registries = arguments.get("registries")
    limit      = int(arguments.get("limit", 50))
    offset     = int(arguments.get("offset", 0))

    results, total = _search_components(
        "", sources=sources, categories=categories, registries=registries,
        limit=limit, offset=offset,
    )

    lines = [f"Components in catalog: {total} matching"]
    if sources:    lines.append(f"Sources: {', '.join(sources)}")
    if categories: lines.append(f"Categories: {', '.join(categories)}")
    lines.append(f"Showing {len(results)} (offset {offset}):\n")

    for comp in results:
        src_label = _SOURCE_LABELS.get(comp["source"], comp["source"])
        reg = comp.get("registry", "")
        reg_str = f"[{reg}] " if reg else ""
        lines.append(f"  {comp['name']} ({src_label}) {reg_str}· {comp.get('category', 'other')}")

    return [TextContent(type="text", text="\n".join(lines))]


def _tool_view(arguments: dict[str, Any]) -> list[TextContent]:
    comp_name = arguments["name"]
    comp = _unified.get(comp_name)
    if not comp:
        for c in _unified_list:
            if c.get("canonical") == comp_name or c.get("source_name") == comp_name:
                comp = c
                break
    if not comp:
        return [TextContent(type="text", text=f"Component '{comp_name}' not found. Use desnui_search to browse.")]

    src_label = _SOURCE_LABELS.get(comp["source"], comp["source"])
    lines = [
        f"## {comp['name']}",
        "",
        f"**Source:** {src_label}",
        f"**Category:** {comp.get('category', 'other')}",
        f"**Description:** {comp.get('description', 'N/A')}",
    ]
    if comp.get("canonical"):  lines.append(f"**Canonical name:** {comp['canonical']}")
    if comp.get("registry"):   lines.append(f"**Registry:** {comp['registry']}")
    if comp.get("deps"):       lines.append(f"**Dependencies:** {', '.join(comp['deps'])}")
    if comp.get("url"):        lines.append(f"**URL:** {comp['url']}")

    versions: list[dict] = comp.get("versions", [])
    if len(versions) > 1:
        lines.append("")
        lines.append("**All versions across sources:**")
        order = {"shadcn": 0, "coss": 1, "devl": 2}
        for v in sorted(versions, key=lambda x: order.get(x["source"], 99)):
            s_label = _SOURCE_LABELS.get(v["source"], v["source"])
            lines.append(f"  - `{v['versioned_name']}` → {s_label} (`{v['source_name']}`)")

    return [TextContent(type="text", text="\n".join(lines))]


def _tool_resolve(arguments: dict[str, Any]) -> list[TextContent]:
    query = arguments["name"]
    comp = _unified.get(query)
    if not comp:
        for c in _unified_list:
            if c.get("canonical") == query or c.get("source_name") == query:
                comp = c
                break
    if not comp:
        return [TextContent(type="text", text=f"No component matching '{query}' found.")]

    canonical = comp.get("canonical", comp["name"])
    versions: list[dict] = comp.get("versions", [])

    if len(versions) <= 1:
        s_label = _SOURCE_LABELS.get(comp["source"], comp["source"])
        return [TextContent(
            type="text",
            text=f"**{comp['name']}** ({s_label}) — unique to {s_label} (no cross-source duplicates).",
        )]

    lines = [f"## Resolution for '{canonical}'", "", f"This component exists in {len(versions)} sources:", ""]
    order = {"shadcn": 0, "coss": 1, "devl": 2}
    for v in sorted(versions, key=lambda x: order.get(x["source"], 99)):
        s_label = _SOURCE_LABELS.get(v["source"], v["source"])
        lines.append(f"  `{v['versioned_name']}` — **{s_label}** (`{v['source_name']}`)")
    lines.append("")
    lines.append("Use these names with `desnui_view` or `desnui_get_add_command`.")
    return [TextContent(type="text", text="\n".join(lines))]


def _tool_get_add_command(arguments: dict[str, Any]) -> list[TextContent]:
    comp_name = arguments["name"]
    comp = _unified.get(comp_name)
    if not comp:
        results, _ = _search_components(comp_name, limit=5)
        if results:
            comp = results[0]
        else:
            return [TextContent(type="text", text=f"Component '{comp_name}' not found.")]

    src         = comp["source"]
    source_name = comp.get("source_name", comp["name"])

    if src == "shadcn":
        cmd = f"npx shadcn@latest add {source_name}"
        lines = [
            f"## Install: {comp['name']} (shadcn/ui)", "",
            "```bash", cmd, "```", "",
            f"Also available via the shadcn MCP: `shadcn_get_add_command_for_items` with `[\"@shadcn/{source_name}\"]`.",
        ]
    elif src == "coss":
        cmd = f"npx shadcn@latest add @coss/{source_name}"
        lines = [
            f"## Install: {comp['name']} (coss/ui)", "",
            "**Single component:**", "```bash", cmd, "```", "",
            "**New project (theme + fonts):**", "```bash", "npx shadcn@latest init @coss/style", "```", "",
            "**All primitives at once:**", "```bash", "npx shadcn@latest add @coss/ui", "```",
        ]
    else:  # devl
        url = comp.get("url", f"https://www.devl.dev/c/{comp.get('category', 'layout')}/{source_name}")
        lines = [
            f"## Install: {comp['name']} (devl.dev)", "",
            "devl.dev components are copy-paste compositions built on coss-ui.",
            "Visit the URL below to copy the source code:", "",
            f"  {url}", "",
            "**Prerequisites:** install coss-ui base first: `npx shadcn@latest add @coss/ui`",
        ]

    return [TextContent(type="text", text="\n".join(lines))]


def _tool_info(_: dict[str, Any]) -> list[TextContent]:
    shadcn_count = sum(1 for c in _unified_list if c["source"] == "shadcn")
    coss_count   = sum(1 for c in _unified_list if c["source"] == "coss")
    devl_count   = sum(1 for c in _unified_list if c["source"] == "devl")
    total        = len(_unified_list)

    dedup_groups: dict[str, list[dict[str, Any]]] = {}
    for c in _unified_list:
        dedup_groups.setdefault(c.get("canonical", c["name"]), []).append(c)
    multi_source = {k: v for k, v in dedup_groups.items() if len(v) > 1}

    cat_counts = _category_counts()
    s = _cat.status()

    lines = [
        "# desnUI Catalog Statistics", "",
        f"**Total components:** {total}",
        f"**Loaded from:** {s['loaded_from']}  (fetched_at: {s['fetched_at'] or 'n/a'})",
        "",
        "| Source | Count |", "|--------|-------|",
        f"| shadcn/ui | {shadcn_count} |",
        f"| coss/ui | {coss_count} |",
        f"| devl.dev | {devl_count} |",
        "",
        f"**Cross-source duplicates:** {len(multi_source)} names exist in 2+ sources",
        "",
        "## Categories",
        "",
        "| Category | Count |", "|----------|-------|",
    ]
    for cat, count in sorted(cat_counts.items(), key=lambda x: x[1], reverse=True):
        lines.append(f"| {cat} | {count} |")

    if s["errors"]:
        lines.append("")
        lines.append("## Last refresh errors")
        for src, msg in s["errors"].items():
            lines.append(f"- **{src}**: {msg}")

    if multi_source:
        lines.append("")
        lines.append(f"## Duplicated Components ({len(multi_source)} groups)")
        for canonical, comps in sorted(multi_source.items())[:30]:
            names = ", ".join(f"{c['name']} ({c['source']})" for c in comps)
            lines.append(f"  - `{canonical}`: {names}")
        if len(multi_source) > 30:
            lines.append(f"  ... and {len(multi_source) - 30} more")

    return [TextContent(type="text", text="\n".join(lines))]


async def _tool_refresh(arguments: dict[str, Any]) -> list[TextContent]:
    force = bool(arguments.get("force", True))
    result = await asyncio.to_thread(_cat.refresh, force)
    _rebuild_unified()
    lines = [
        "## desnUI refresh",
        f"refreshed: {result.get('refreshed')}",
        f"loaded_from: {result.get('loaded_from')}",
        f"fetched_at: {result.get('fetched_at')}",
        f"shadcn={result.get('shadcn_count')}  coss={result.get('coss_count')}  devl={result.get('devl_count')}",
    ]
    if result.get("errors"):
        lines.append("errors:")
        for src, msg in result["errors"].items():
            lines.append(f"  {src}: {msg}")
    return [TextContent(type="text", text="\n".join(lines))]


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _background_refresh() -> None:
    """Best-effort live refresh after startup. Failures are silent — the
    server already loaded usable data from cache or snapshot."""
    try:
        _cat.refresh(force=False)
        _rebuild_unified()
    except Exception:
        pass


def main() -> None:
    threading.Thread(target=_background_refresh, daemon=True).start()

    async def run():
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())

    asyncio.run(run())


if __name__ == "__main__":
    main()
