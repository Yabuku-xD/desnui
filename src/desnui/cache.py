"""
On-disk catalog cache.

Layout: ~/.cache/desnui/catalog.json
Schema: {"fetched_at": iso8601, "shadcn": [...], "coss": [...], "devl": [...]}

A bundled snapshot.json ships inside the package as a last-resort fallback
so the server starts cold without a network call.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

CACHE_TTL_SECONDS = 24 * 60 * 60  # 24h

_BUNDLED_SNAPSHOT = Path(__file__).parent / "snapshot.json"


def cache_path() -> Path:
    base = os.environ.get("DESNUI_CACHE_DIR")
    if base:
        return Path(base) / "catalog.json"
    return Path.home() / ".cache" / "desnui" / "catalog.json"


def load_cache() -> Optional[dict[str, Any]]:
    """Load the on-disk cache. Returns None if missing or unreadable."""
    p = cache_path()
    if not p.exists():
        return None
    try:
        with p.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def save_cache(payload: dict[str, Any]) -> None:
    p = cache_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {**payload, "fetched_at": datetime.now(timezone.utc).isoformat()}
    tmp = p.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    tmp.replace(p)


def is_fresh(payload: dict[str, Any], ttl: int = CACHE_TTL_SECONDS) -> bool:
    fetched_at = payload.get("fetched_at")
    if not fetched_at:
        return False
    try:
        ts = datetime.fromisoformat(fetched_at).timestamp()
    except (ValueError, TypeError):
        return False
    return (time.time() - ts) < ttl


def load_bundled_snapshot() -> Optional[dict[str, Any]]:
    """Load the snapshot.json that ships inside the package."""
    if not _BUNDLED_SNAPSHOT.exists():
        return None
    try:
        with _BUNDLED_SNAPSHOT.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None
