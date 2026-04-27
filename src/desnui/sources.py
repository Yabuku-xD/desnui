"""
Live fetchers for the three upstream sources.

Each fetcher returns a list of normalized component dicts:
    {name, source, category, description, url, deps, registry, source_name}

Fetchers are best-effort: on any error they raise; callers decide whether
to use a cached/bundled fallback.
"""

from __future__ import annotations

import re
from typing import Any

import httpx

# Endpoints discovered empirically — they are stable URLs documented or
# heavily relied on by upstream tooling. devl is reverse-engineered from
# its JS bundle (no public API).
SHADCN_REGISTRY = "https://ui.shadcn.com/r/index.json"
COSS_REGISTRY = "https://coss.com/ui/r/registry.json"
DEVL_HOMEPAGE = "https://www.devl.dev/"
DEVL_BASE = "https://www.devl.dev"

USER_AGENT = "desnui/0.2 (+https://github.com/Yabuku-xD/desnui)"
HTTP_TIMEOUT = 30.0


def _client() -> httpx.Client:
    return httpx.Client(
        timeout=HTTP_TIMEOUT,
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
        follow_redirects=True,
    )


# ---------------------------------------------------------------------------
# Heuristic category inference
# ---------------------------------------------------------------------------

# Mapping from name keyword → canonical category. First match wins.
# Same taxonomy used across all three sources so categories are comparable.
_CATEGORY_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(button|action|cta|fab)\b"),                                "action"),
    (re.compile(r"\b(login|signup|sign-?in|sign-?up|otp|register|auth|reset|forgot|onboarding|waitlist|verify|check-?email|magic-?link)\b"), "auth"),
    (re.compile(r"\b(dashboard|analytic|metric|kpi|stat)\b"),                   "dashboard"),
    (re.compile(r"\b(chart|graph|sparkline|histogram|gauge)\b"),                "chart"),
    (re.compile(r"\b(table|datatable|grid|list-view)\b"),                       "table"),
    (re.compile(r"\b(filter|search-?bar|toolbar)\b"),                           "filter"),
    (re.compile(r"\b(empty|zero-?state|no-?data)\b"),                           "empty-state"),
    (re.compile(r"\b(setting|preference|config|account|billing|workspace|profile)\b"), "settings"),
    (re.compile(r"\b(price|pricing|plan|subscription|checkout)\b"),             "pricing"),
    (re.compile(r"\b(timeline|activity|feed|history)\b"),                       "timeline"),
    (re.compile(r"\b(toast|notification-?banner|snackbar)\b"),                  "toast"),
    (re.compile(r"\b(tour|coachmark|walkthrough|hint)\b"),                      "tour"),
    (re.compile(r"\b(thread|comment|discussion|message-?list)\b"),              "thread"),
    (re.compile(r"\b(calendar|date-?picker|date-?range|scheduler)\b"),         "calendar"),
    (re.compile(r"\b(modal)\b"),                                                "modal"),
    (re.compile(r"\b(dialog|drawer|sheet|popover|tooltip|hover-?card|preview-?card|menu|menubar|context-?menu|dropdown|alert-?dialog|command|combobox|palette)\b"), "overlay"),
    (re.compile(r"\b(tab|sidebar|breadcrumb|pagination|navigation|nav|rail|tree)\b"), "navigation"),
    (re.compile(r"\b(card)\b"),                                                 "card"),
    (re.compile(r"\b(form|field|fieldset|input-?group|label|group)\b"),         "form"),
    (re.compile(r"\b(input|textarea|select|checkbox|radio|switch|slider|toggle|number|combobox|autocomplete|meter)\b"), "input"),
    (re.compile(r"\b(alert|skeleton|progress|spinner|empty|banner|status)\b"), "feedback"),
    (re.compile(r"\b(badge|avatar|item|chip|tag|pill|chart)\b"),                "display"),
    (re.compile(r"\b(accordion|collapsible|carousel|aspect|frame|scroll|separator|resizable|layout|app-?shell|pane|focus-?mode|canvas|split)\b"), "layout"),
]


def infer_category(name: str, fallback: str = "utility") -> str:
    n = name.lower()
    for rx, cat in _CATEGORY_RULES:
        if rx.search(n):
            return cat
    return fallback


# ---------------------------------------------------------------------------
# shadcn/ui
# ---------------------------------------------------------------------------

def fetch_shadcn() -> list[dict[str, Any]]:
    """Fetch the shadcn/ui component registry."""
    with _client() as client:
        resp = client.get(SHADCN_REGISTRY)
        resp.raise_for_status()
        items = resp.json()

    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if not name:
            continue
        deps = item.get("dependencies") or []
        # shadcn /r/index.json only exposes registry:ui items; classify accordingly.
        registry_type = item.get("type", "registry:ui").split(":")[-1]

        out.append({
            "name": name,
            "source": "shadcn",
            "source_name": name,
            "category": infer_category(name),
            "description": _shadcn_description(name),
            "url": f"https://ui.shadcn.com/docs/components/{name}",
            "deps": list(deps) if deps else None,
            "registry": registry_type,
        })
    return out


def _shadcn_description(name: str) -> str:
    # The public registry index doesn't include a description field; synthesize
    # a stable one from the name. Better than empty; still searchable.
    pretty = name.replace("-", " ")
    return f"shadcn/ui {pretty} component."


# ---------------------------------------------------------------------------
# coss/ui
# ---------------------------------------------------------------------------

def fetch_coss() -> list[dict[str, Any]]:
    """Fetch the coss/ui component registry."""
    with _client() as client:
        resp = client.get(COSS_REGISTRY)
        resp.raise_for_status()
        data = resp.json()

    items = data.get("items") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ValueError("coss registry has unexpected shape")

    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        type_ = item.get("type", "")
        if not name or type_ in {"registry:style", "registry:font", "registry:lib"}:
            # Skip non-component artifacts (themes, fonts, internal libs).
            continue
        if name == "ui":
            # The aggregate "install everything" meta-entry, not a real component.
            continue

        registry_type = type_.split(":")[-1] if type_ else "ui"
        deps = item.get("dependencies") or []
        description = item.get("description") or _coss_description(name, registry_type)
        categories = item.get("categories") or []
        category = categories[0] if categories else infer_category(name)

        out.append({
            "name": name,
            "source": "coss",
            "source_name": name,
            "category": category,
            "description": description,
            "url": f"https://coss.com/ui/docs/components/{name}",
            "deps": list(deps) if deps else None,
            "registry": registry_type,
        })
    return out


def _coss_description(name: str, kind: str) -> str:
    pretty = name.replace("-", " ")
    return f"coss/ui {pretty} ({kind})."


# ---------------------------------------------------------------------------
# devl.dev
# ---------------------------------------------------------------------------

# devl is a Vite SPA with no public JSON API. The full catalog is statically
# embedded in a JS chunk named designs-<hash>.js, referenced from any HTML
# page. The hash changes on every deploy so we discover the URL at runtime.
_DESIGNS_CHUNK_PATTERN = re.compile(r"/assets/designs-[A-Za-z0-9_-]+\.js")
# Each design entry looks like {slug:`x`,title:`Y`,blurb:`Z`}
_DESIGN_ENTRY = re.compile(r"\{slug:`([^`]+)`,title:`([^`]+)`,blurb:`([^`]*)`\}")
# Each category section starts with {slug:`name`,title:`Title`,blurb:`...`,Icon:..,designs:[...]}
_CATEGORY_SECTION = re.compile(
    r"\{slug:`([^`]+)`,title:`([^`]+)`,blurb:`([^`]*)`,Icon:[^,]+,designs:\[(.*?)\]\}",
    re.DOTALL,
)


def fetch_devl() -> list[dict[str, Any]]:
    """Scrape the devl.dev catalog from its JS bundle."""
    with _client() as client:
        page = client.get(DEVL_HOMEPAGE).text
        designs_match = _DESIGNS_CHUNK_PATTERN.search(page)
        if not designs_match:
            raise RuntimeError("devl: designs chunk reference not found in homepage")
        designs_js = client.get(DEVL_BASE + designs_match.group(0)).text

    out: list[dict[str, Any]] = []
    for m in _CATEGORY_SECTION.finditer(designs_js):
        cat_slug, _cat_title, _cat_blurb, designs_block = m.groups()
        for d in _DESIGN_ENTRY.finditer(designs_block):
            slug, title, blurb = d.groups()
            out.append({
                "name": slug,
                "source": "devl",
                "source_name": slug,
                "category": _devl_category_for(cat_slug),
                "description": f"{title} — {blurb}" if blurb else title,
                "url": f"{DEVL_BASE}/c/{cat_slug}/{slug}",
                "deps": ["@coss/ui"],
                "registry": "composition",
            })
    if not out:
        raise RuntimeError("devl: parsed 0 designs (bundle layout may have changed)")
    return out


# Map devl's top-level slugs to our canonical taxonomy.
_DEVL_CATEGORY_MAP = {
    "layouts":       "layout",
    "forms":         "form",
    "auth":          "auth",
    "dashboards":    "dashboard",
    "tables":        "table",
    "charts":        "chart",
    "filters":       "filter",
    "empty-states":  "empty-state",
    "settings":      "settings",
    "cards":         "card",
    "modals":        "modal",
    "calendars":     "calendar",
    "pricing":       "pricing",
    "profile":       "profile",
    "timelines":     "timeline",
    "toasts":        "toast",
    "tours":         "tour",
    "threads":       "thread",
}


def _devl_category_for(slug: str) -> str:
    return _DEVL_CATEGORY_MAP.get(slug, slug)


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def fetch_all() -> dict[str, list[dict[str, Any]]]:
    """Fetch all three sources. Per-source failures are isolated — a failed
    source returns an empty list and a recorded error rather than raising."""
    result: dict[str, Any] = {"shadcn": [], "coss": [], "devl": [], "errors": {}}

    for src, fn in (("shadcn", fetch_shadcn), ("coss", fetch_coss), ("devl", fetch_devl)):
        try:
            result[src] = fn()
        except Exception as exc:
            result["errors"][src] = f"{type(exc).__name__}: {exc}"

    return result
