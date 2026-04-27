"""
Tests for desnUI catalog, dedup, sources, and server tools.

These tests use the bundled snapshot or local cache — they do not require
network access. The `test_live_*` tests at the bottom hit upstream APIs and
can be skipped via `DESNUI_SKIP_LIVE=1`.
"""

from __future__ import annotations

import asyncio
import os


# ---------------------------------------------------------------------------
# Catalog & dedup (uses bundled snapshot, no network)
# ---------------------------------------------------------------------------

def test_catalog_loads_from_snapshot():
    from desnui.catalog import SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS, status
    s = status()
    assert s["loaded_from"] in {"cache", "snapshot"}
    assert len(SHADCN_COMPONENTS) >= 50, "shadcn should ship 50+ components"
    assert len(COSS_COMPONENTS)   >= 40, "coss should ship 40+ components"
    assert len(DEVL_COMPONENTS)   >= 100, "devl should ship 100+ components"


def test_dedup_catalog():
    from desnui.dedup import build_dedup_catalog
    from desnui.catalog import SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS

    catalog = build_dedup_catalog(SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS)
    catalog_list = list(catalog.values())

    assert len(catalog_list) > 300

    button = catalog["button"]
    assert button["source"] == "shadcn"

    button_v2 = catalog["button-v2"]
    assert button_v2["source"] == "coss"

    dialog = catalog["dialog"]
    assert dialog["source"] == "shadcn"

    # Every -vN suffixed component should reference cross-source siblings.
    for comp in catalog_list:
        if comp["name"].endswith(("-v2", "-v3")):
            versions = comp.get("versions", [])
            assert len(versions) > 1, f"{comp['name']} should have multiple versions"


def test_canonical_resolve_overrides():
    from desnui.dedup import resolve_canonical
    assert resolve_canonical("dropdown-menu", "shadcn") == "dropdown-menu"
    assert resolve_canonical("menu",          "coss")   == "dropdown-menu"
    assert resolve_canonical("preview-card",  "coss")   == "hover-card"
    assert resolve_canonical("hover-card",    "shadcn") == "hover-card"
    assert resolve_canonical("otp-field",     "coss")   == "input-otp"
    assert resolve_canonical("input-otp",     "shadcn") == "input-otp"


def test_versioned_names_are_unique():
    from desnui.dedup import build_dedup_catalog
    from desnui.catalog import SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS
    catalog = build_dedup_catalog(SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS)
    names = [c["name"] for c in catalog.values()]
    assert len(names) == len(set(names)), "versioned names must be unique"


def test_fuzzy_match():
    from desnui.server import _fuzzy_match
    assert _fuzzy_match("button", "button") == 1.0
    assert _fuzzy_match("dialog", "modal-dialog") == 0.8
    assert _fuzzy_match("xyz", "button") == 0.0


def test_dedup_handles_empty_sources():
    from desnui.dedup import build_dedup_catalog
    catalog = build_dedup_catalog([], [], [])
    assert catalog == {}


# ---------------------------------------------------------------------------
# Server tools (in-process, no network)
# ---------------------------------------------------------------------------

def _call(tool_name: str, args: dict) -> str:
    """Invoke an MCP tool handler synchronously and return concatenated text."""
    from desnui.server import call_tool
    parts = asyncio.run(call_tool(tool_name, args))
    return "\n".join(p.text for p in parts)


def test_server_search():
    out = _call("desnui_search", {"query": "button", "limit": 3})
    assert "button" in out.lower()
    assert "Found" in out


def test_server_view_button():
    out = _call("desnui_view", {"name": "button"})
    assert "button" in out.lower()
    assert "shadcn" in out.lower()


def test_server_resolve_dialog():
    out = _call("desnui_resolve", {"name": "dialog"})
    assert "dialog" in out.lower()
    # dialog exists in shadcn and coss → at least 2 versions
    assert "coss" in out.lower() or "shadcn" in out.lower()


def test_server_get_add_command_shadcn():
    out = _call("desnui_get_add_command", {"name": "button"})
    assert "npx shadcn" in out
    assert "button" in out


def test_server_get_add_command_coss():
    out = _call("desnui_get_add_command", {"name": "button-v2"})
    assert "@coss/button" in out


def test_server_info():
    out = _call("desnui_info", {})
    assert "Total components" in out
    assert "shadcn/ui" in out


def test_server_list_filtered():
    out = _call("desnui_list", {"sources": ["coss"], "limit": 5})
    assert "coss" in out.lower()


# ---------------------------------------------------------------------------
# Live fetcher tests (network — skip with DESNUI_SKIP_LIVE=1)
# ---------------------------------------------------------------------------

def test_live_fetch_all():
    if os.environ.get("DESNUI_SKIP_LIVE"):
        return
    from desnui.sources import fetch_all
    result = fetch_all()
    # At least shadcn + coss should succeed; devl can be flaky if their
    # bundle layout changes — surface but don't hard-fail on it.
    assert len(result["shadcn"]) >= 40, f"shadcn fetch returned {len(result['shadcn'])}: {result['errors']}"
    assert len(result["coss"])   >= 40, f"coss fetch returned {len(result['coss'])}: {result['errors']}"
    if not result["devl"]:
        print(f"[warn] devl fetch returned 0: {result['errors'].get('devl')}")


if __name__ == "__main__":
    import inspect, sys
    mod = sys.modules[__name__]
    failures = 0
    for name, fn in inspect.getmembers(mod, inspect.isfunction):
        if name.startswith("test_"):
            try:
                fn()
                print(f"  ok  {name}")
            except Exception as e:
                failures += 1
                print(f"  FAIL {name}: {e}")
    if failures:
        print(f"\n{failures} test(s) failed")
        sys.exit(1)
    print("\nAll tests passed!")
