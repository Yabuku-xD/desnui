"""
Dynamic catalog for desnUI.

Resolution order at import time (no network):
  1. On-disk cache at ~/.cache/desnui/catalog.json (if present, regardless of TTL).
  2. Bundled snapshot.json that ships inside the package.
  3. Empty lists (server still starts, but warns until refresh runs).

The fresh-fetch path runs explicitly via `refresh()` — typically called
in a background thread on first server start, or via the desnui_refresh tool.

Module-level lists (SHADCN_COMPONENTS, COSS_COMPONENTS, DEVL_COMPONENTS) are
mutated in-place by refresh(); never rebound. Callers that hold references
see the latest data.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from .cache import is_fresh, load_bundled_snapshot, load_cache, save_cache
from .sources import fetch_all

SHADCN_COMPONENTS: list[dict[str, Any]] = []
COSS_COMPONENTS: list[dict[str, Any]] = []
DEVL_COMPONENTS: list[dict[str, Any]] = []

_state: dict[str, Any] = {
    "loaded_from": None,        # "cache" | "snapshot" | "live" | None
    "fetched_at": None,         # iso8601 string
    "errors": {},               # per-source fetch errors from last refresh
}


def _apply(payload: dict[str, Any], source_label: str) -> None:
    """Replace catalog contents in-place from a payload dict."""
    SHADCN_COMPONENTS[:] = list(payload.get("shadcn", []) or [])
    COSS_COMPONENTS[:]   = list(payload.get("coss", []) or [])
    DEVL_COMPONENTS[:]   = list(payload.get("devl", []) or [])
    _state["loaded_from"] = source_label
    _state["fetched_at"]  = payload.get("fetched_at")
    _state["errors"]      = payload.get("errors", {}) or {}


def load_initial() -> None:
    """Populate catalogs from cache or bundled snapshot. No network."""
    cached = load_cache()
    if cached and (cached.get("shadcn") or cached.get("coss") or cached.get("devl")):
        _apply(cached, "cache")
        return
    bundled = load_bundled_snapshot()
    if bundled:
        _apply(bundled, "snapshot")
        return
    _apply({}, "empty")


def refresh(force: bool = False) -> dict[str, Any]:
    """Fetch live data and update the catalog + cache. Returns status dict.

    If `force` is False and the on-disk cache is still fresh (< TTL), returns
    early without hitting the network.
    """
    if not force:
        cached = load_cache()
        if cached and is_fresh(cached):
            _apply(cached, "cache")
            return {"refreshed": False, "reason": "cache fresh", **status()}

    result = fetch_all()
    payload = {
        "shadcn": result.get("shadcn", []),
        "coss":   result.get("coss", []),
        "devl":   result.get("devl", []),
        "errors": result.get("errors", {}),
    }

    have_any = bool(payload["shadcn"] or payload["coss"] or payload["devl"])
    if have_any:
        save_cache(payload)
        # Re-load to pick up the fetched_at stamp save_cache adds.
        latest = load_cache() or payload
        _apply(latest, "live")
        return {"refreshed": True, **status()}

    # Total fetch failure — keep whatever was loaded; return error info.
    _state["errors"] = payload["errors"]
    return {"refreshed": False, "reason": "all sources failed", **status()}


def status() -> dict[str, Any]:
    return {
        "loaded_from": _state["loaded_from"],
        "fetched_at":  _state["fetched_at"],
        "shadcn_count": len(SHADCN_COMPONENTS),
        "coss_count":   len(COSS_COMPONENTS),
        "devl_count":   len(DEVL_COMPONENTS),
        "errors":       dict(_state["errors"]),
    }


# Populate at import so plain `from desnui.catalog import SHADCN_COMPONENTS`
# returns useful data without forcing callers to await a fetch.
load_initial()
