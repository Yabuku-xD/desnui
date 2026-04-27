"""
Deduplication engine for desnUI.
Handles naming collisions across sources (shadcn, coss, devl).

Tier 1: Exact name match (case-insensitive, kebab-normalized)
Tier 2: Alias/normalized match
Tier 3: Manual override mappings

Source priority: shadcn > coss > devl
First occurrence gets base name, subsequent get -v2, -v3.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

SOURCE_PRIORITY = ["shadcn", "coss", "devl"]

# Manual mappings for known equivalences where automated matching fails.
# Keys are the canonical normalized name.
MANUAL_MAPPINGS: dict[str, dict[str, Optional[str]]] = {
    "alert-dialog":    {"shadcn": "alert-dialog",    "coss": "alert-dialog",    "devl": None},
    "command":         {"shadcn": "command",         "coss": "command",         "devl": "command-palette"},
    "date-picker":     {"shadcn": None,              "coss": "date-picker",     "devl": "date-range"},
    "input-otp":       {"shadcn": "input-otp",       "coss": "otp-field",       "devl": None},
    "otp-verify":      {"shadcn": None,              "coss": None,              "devl": "otp-verify"},
    "navigation-menu": {"shadcn": "navigation-menu", "coss": None,              "devl": None},
    "sonner":          {"shadcn": "sonner",          "coss": "toast",           "devl": None},
    "dropdown-menu":   {"shadcn": "dropdown-menu",   "coss": "menu",            "devl": None},
    "textarea":        {"shadcn": "textarea",        "coss": "textarea",        "devl": None},
    "select":          {"shadcn": "select",           "coss": "select",          "devl": None},
    "input":           {"shadcn": "input",           "coss": "input",           "devl": None},
    "button":          {"shadcn": "button",          "coss": "button",          "devl": None},
    "dialog":          {"shadcn": "dialog",          "coss": "dialog",          "devl": None},
    "drawer":          {"shadcn": "drawer",          "coss": "drawer",          "devl": None},
    "sheet":           {"shadcn": "sheet",           "coss": "sheet",           "devl": None},
    "popover":         {"shadcn": "popover",         "coss": "popover",         "devl": None},
    "tooltip":         {"shadcn": "tooltip",         "coss": "tooltip",         "devl": None},
    "checkbox":        {"shadcn": "checkbox",        "coss": "checkbox",        "devl": None},
    "radio-group":     {"shadcn": "radio-group",     "coss": "radio-group",     "devl": None},
    "switch":          {"shadcn": "switch",          "coss": "switch",          "devl": None},
    "slider":          {"shadcn": "slider",          "coss": "slider",          "devl": None},
    "calendar":        {"shadcn": "calendar",        "coss": "calendar",        "devl": None},
    "progress":        {"shadcn": "progress",        "coss": "progress",        "devl": None},
    "skeleton":        {"shadcn": "skeleton",        "coss": "skeleton",        "devl": None},
    "scroll-area":     {"shadcn": "scroll-area",     "coss": "scroll-area",     "devl": None},
    "separator":       {"shadcn": "separator",       "coss": "separator",       "devl": None},
    "card":            {"shadcn": "card",            "coss": "card",            "devl": None},
    "table":           {"shadcn": "table",           "coss": "table",           "devl": None},
    "badge":           {"shadcn": "badge",           "coss": "badge",           "devl": None},
    "avatar":          {"shadcn": "avatar",          "coss": "avatar",          "devl": None},
    "accordion":       {"shadcn": "accordion",       "coss": "accordion",       "devl": None},
    "tabs":            {"shadcn": "tabs",             "coss": "tabs",            "devl": None},
    "breadcrumb":      {"shadcn": "breadcrumb",      "coss": "breadcrumb",      "devl": None},
    "pagination":      {"shadcn": "pagination",      "coss": "pagination",      "devl": None},
    "collapsible":     {"shadcn": "collapsible",     "coss": "collapsible",     "devl": None},
    "toggle":          {"shadcn": "toggle",          "coss": "toggle",          "devl": None},
    "toggle-group":    {"shadcn": "toggle-group",    "coss": "toggle-group",    "devl": None},
    "sidebar":         {"shadcn": "sidebar",         "coss": "sidebar",         "devl": None},
    "toolbar":         {"shadcn": None,              "coss": "toolbar",         "devl": None},
    "kbd":             {"shadcn": "kbd",             "coss": "kbd",             "devl": None},
    "label":           {"shadcn": "label",           "coss": "label",           "devl": None},
    "empty":           {"shadcn": "empty",           "coss": "empty",           "devl": None},
    "spinner":         {"shadcn": "spinner",         "coss": "spinner",         "devl": None},
    "form":            {"shadcn": "form",            "coss": "form",            "devl": None},
    "field":           {"shadcn": "field",           "coss": "field",           "devl": None},
    "input-group":     {"shadcn": "input-group",     "coss": "input-group",     "devl": None},
    "hover-card":      {"shadcn": "hover-card",      "coss": "preview-card",    "devl": "hover-card"},
    "combobox":        {"shadcn": "combobox",        "coss": "combobox",        "devl": None},
    "context-menu":    {"shadcn": "context-menu",    "coss": None,              "devl": None},
    "menubar":         {"shadcn": "menubar",         "coss": None,              "devl": None},
    "resizable":       {"shadcn": "resizable",       "coss": None,              "devl": None},
}


def normalize_name(name: str) -> str:
    """Normalize a component name for comparison: lowercase, kebab-case, strip spaces."""
    name = name.lower().strip()
    name = re.sub(r'[\s_]+', '-', name)
    name = re.sub(r'[^a-z0-9-]', '', name)
    name = re.sub(r'-+', '-', name)
    return name.strip('-')


def resolve_canonical(component_name: str, source: str) -> str:
    """
    Given a component name and its source, return the canonical normalized name
    that should be used for grouping/dedup across sources.
    """
    normalized = normalize_name(component_name)

    # Check manual mappings first
    for canonical, mapping in MANUAL_MAPPINGS.items():
        if mapping.get(source) == component_name or mapping.get(source) == normalized:
            return canonical
        if normalized == canonical and mapping.get(source):
            return canonical

    return normalized


@dataclass
class VersionEntry:
    """Structured version info for a component occurrence."""
    source: str
    source_name: str
    versioned_name: str


def _assign_versions(
    base_name: str, occurrences: list[tuple[str, str, dict[str, Any]]]
) -> list[VersionEntry]:
    """
    Assign versioned names to each occurrence.
    
    Rules:
    - First occurrence (by source priority) gets ``base_name``.
    - If a subsequent occurrence is from a DIFFERENT source, it gets ``{base_name}-v{N}``.
    - If a subsequent occurrence has the same (source, name) as a prior one
      (same-source same-name, different category), it gets ``{name}-{category}``.
    """
    result: list[VersionEntry] = []
    cross_source_count = 0
    seen_sources: set[str] = set()
    seen_src_name: set[tuple[str, str]] = set()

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

                result.append(VersionEntry(
                    source=src,
                    source_name=name,
                    versioned_name=versioned,
                ))
            else:
                # Same-source same-name duplicate — disambiguate by category
                result.append(VersionEntry(
                    source=src,
                    source_name=name,
                    versioned_name=f"{name}-{category}",
                ))

    return result


def build_dedup_catalog(
    shadcn_components: list[dict[str, Any]],
    coss_components: list[dict[str, Any]],
    devl_components: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """
    Build a unified catalog with deduplicated component names.
    Returns a dict keyed by versioned name, each value being a unified component entry.
    """
    # Group by canonical name
    groups: dict[str, list[tuple[str, str, dict[str, Any]]]] = {}

    for comp in shadcn_components:
        name = comp["name"]
        canonical = resolve_canonical(name, "shadcn")
        groups.setdefault(canonical, []).append(("shadcn", name, comp))

    for comp in coss_components:
        name = comp["name"]
        canonical = resolve_canonical(name, "coss")
        groups.setdefault(canonical, []).append(("coss", name, comp))

    for comp in devl_components:
        name = comp["name"]
        canonical = resolve_canonical(name, "devl")
        groups.setdefault(canonical, []).append(("devl", name, comp))

    catalog: dict[str, dict[str, Any]] = {}

    for canonical, occurrences in groups.items():
        version_entries = _assign_versions(canonical, occurrences)

        for i, (source, name, entry) in enumerate(occurrences):
            ve = version_entries[i]
            versioned = ve.versioned_name

            # Build cross-source version summary from the version entries
            # (version_entries is already deduplicated per occurrence)
            versions_list: list[dict[str, str]] = [
                {
                    "source": v.source,
                    "source_name": v.source_name,
                    "versioned_name": v.versioned_name,
                }
                for v in version_entries
            ]

            catalog[versioned] = {
                **entry,
                "name": versioned,
                "canonical": canonical,
                "source": source,
                "source_name": name,
                "versions": versions_list,
            }

    return catalog
