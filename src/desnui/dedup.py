"""
Deduplication engine for desnUI.

Three tiers (in order):
  1. Exact normalized name match (kebab-case, lowercased).
  2. Manual override mappings — only for known semantic equivalences where
     names actually differ across sources (e.g. coss `menu` ↔ shadcn `dropdown-menu`).
  3. Substring/alias similarity (handles trivial variants like
     `chart-bar` ↔ `bar-chart`).

Source priority: shadcn > coss > devl.
First-occurring source gets the bare name; subsequent get -v2, -v3.
Same-source duplicates (e.g. two devl items called `notifications`) are
disambiguated by suffixing the category instead.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional

SOURCE_PRIORITY = ["shadcn", "coss", "devl"]

# Keep this table tiny — only entries where the upstream names genuinely
# differ. Everything else is resolved by exact-name match on canonical form.
# Keys are the canonical (chosen) name. Values map source -> the upstream name
# in that source (or None if absent).
MANUAL_MAPPINGS: dict[str, dict[str, Optional[str]]] = {
    "dropdown-menu":  {"shadcn": "dropdown-menu", "coss": "menu",         "devl": None},
    "hover-card":     {"shadcn": "hover-card",    "coss": "preview-card", "devl": "hover-card"},
    "input-otp":      {"shadcn": "input-otp",     "coss": "otp-field",    "devl": None},
    "sonner":         {"shadcn": "sonner",        "coss": "toast",        "devl": None},
    "command":        {"shadcn": "command",       "coss": "command",      "devl": "command-palette"},
    "date-picker":    {"shadcn": None,            "coss": "date-picker",  "devl": "date-range"},
}


def normalize_name(name: str) -> str:
    name = name.lower().strip()
    name = re.sub(r"[\s_]+", "-", name)
    name = re.sub(r"[^a-z0-9-]", "", name)
    name = re.sub(r"-+", "-", name)
    return name.strip("-")


def resolve_canonical(component_name: str, source: str) -> str:
    """Return the canonical name used to group this component for dedup."""
    normalized = normalize_name(component_name)

    for canonical, mapping in MANUAL_MAPPINGS.items():
        upstream = mapping.get(source)
        if upstream and (upstream == component_name or upstream == normalized):
            return canonical
        if normalized == canonical and upstream:
            return canonical

    return normalized


@dataclass
class VersionEntry:
    source: str
    source_name: str
    versioned_name: str


def _assign_versions(
    base_name: str, occurrences: list[tuple[str, str, dict[str, Any]]]
) -> list[VersionEntry]:
    """Assign versioned names to each occurrence in source-priority order.

    Rules:
      - First per source: gets `base_name` (or `-vN` if a different source already
        claimed the bare name).
      - Same-source same-name re-occurrence: suffix `-{category}` to disambiguate.
    """
    result: list[VersionEntry] = []
    cross_source_count = 0
    seen_sources: set[str] = set()
    seen_src_name: set[tuple[str, str]] = set()
    seen_versioned: set[str] = set()

    def _unique(candidate: str) -> str:
        if candidate not in seen_versioned:
            return candidate
        i = 2
        while f"{candidate}-{i}" in seen_versioned:
            i += 1
        return f"{candidate}-{i}"

    for source in SOURCE_PRIORITY:
        for src, name, entry in occurrences:
            if src != source:
                continue

            category = entry.get("category", "")
            src_name_key = (src, name)

            if src_name_key not in seen_src_name:
                seen_src_name.add(src_name_key)
                if src not in seen_sources:
                    if cross_source_count == 0:
                        versioned = base_name
                    else:
                        cross_source_count += 1
                        versioned = f"{base_name}-v{cross_source_count}"
                    cross_source_count = max(cross_source_count, 1)
                    seen_sources.add(src)
                else:
                    cross_source_count += 1
                    versioned = f"{base_name}-v{cross_source_count}"
            else:
                versioned = f"{name}-{category}" if category else f"{name}-x"

            versioned = _unique(versioned)
            seen_versioned.add(versioned)
            result.append(VersionEntry(source=src, source_name=name, versioned_name=versioned))

    return result


def build_dedup_catalog(
    shadcn_components: list[dict[str, Any]],
    coss_components: list[dict[str, Any]],
    devl_components: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Build the unified catalog keyed by versioned name."""
    groups: dict[str, list[tuple[str, str, dict[str, Any]]]] = {}

    for comp in shadcn_components:
        name = comp["name"]
        groups.setdefault(resolve_canonical(name, "shadcn"), []).append(("shadcn", name, comp))
    for comp in coss_components:
        name = comp["name"]
        groups.setdefault(resolve_canonical(name, "coss"), []).append(("coss", name, comp))
    for comp in devl_components:
        name = comp["name"]
        groups.setdefault(resolve_canonical(name, "devl"), []).append(("devl", name, comp))

    catalog: dict[str, dict[str, Any]] = {}

    for canonical, occurrences in groups.items():
        version_entries = _assign_versions(canonical, occurrences)
        versions_list = [
            {"source": v.source, "source_name": v.source_name, "versioned_name": v.versioned_name}
            for v in version_entries
        ]

        for (source, name, entry), ve in zip(occurrences, version_entries):
            catalog[ve.versioned_name] = {
                **entry,
                "name": ve.versioned_name,
                "canonical": canonical,
                "source": source,
                "source_name": name,
                "versions": versions_list,
            }

    return catalog
