---
name: desnui
description: Unified UI component aggregator for shadcn/ui, coss/ui, and devl.dev. Use when building UIs, searching for components, or needing to install components from any of these three sources. Handles cross-source deduplication automatically — same component names across sources get versioned (v2, v3) rather than overwritten. Use desnui_search to find components, desnui_resolve to see cross-source alternatives, and desnui_get_add_command for install instructions.
compatibility: Works with React projects using Tailwind CSS. shadcn components use Radix primitives; coss components use Base UI primitives; devl components are compositions built on coss-ui.
license: MIT
---

# desnUI — Unified UI Component Access

Access components from three major UI sources through a single MCP interface, with automatic deduplication.

## Sources

### shadcn/ui (primary)
Standard UI primitives built on Radix UI. ~57 components plus blocks, examples, and charts. Use for Radix-based projects.
- Registry: `@shadcn`
- Install: `npx shadcn@latest add <component>`
- Docs: `https://ui.shadcn.com/docs`

### coss/ui (v2 alternate)
Modern component library built on Base UI + Tailwind v4. 53 primitives + 484 particles. Use for Base UI / Tailwind v4 projects.
- Registry: `@coss`
- Install: `npx shadcn@latest add @coss/<component>`
- Docs: `https://coss.com/ui/docs`

### devl.dev (compositions)
158 production-ready compositions and page patterns built on coss-ui. Use for page-level layouts, dashboards, settings pages, etc.
- Install: Copy-paste from `https://www.devl.dev/c/<category>/<name>`
- Requires coss-ui primitives

## Naming & Deduplication

When the same component name exists across multiple sources, automatic versioning is applied:

| Component | Source |
|-----------|--------|
| `button` | shadcn/ui |
| `button-v2` | coss/ui |
| `button-v3` | devl.dev |

The first-occurring source (by priority: shadcn > coss > devl) gets the base name. Use `desnui_resolve <name>` to see all versions of a component.

## Tools

| Tool | Purpose |
|------|---------|
| `desnui_search` | Fuzzy search across all three sources |
| `desnui_list` | Browse catalog by source, category, or registry type |
| `desnui_view` | View component details (description, deps, URL) |
| `desnui_resolve` | Show all cross-source versions of a component |
| `desnui_get_add_command` | Get the CLI install command for any component |
| `desnui_info` | Catalog statistics, categories, dedup summary |

## Source-Specific Guidance

### shadcn/ui Component Rules

When using shadcn components, follow these rules from the shadcn skill:

- **Use existing components first** — check registries before writing custom UI.
- **Compose, don't reinvent** — Settings = Tabs + Card + form controls. Dashboard = Sidebar + Card + Chart + Table.
- **Use semantic colors** — `bg-primary`, `text-muted-foreground` — never raw hex values.
- **className for layout, not styling** — Never override component colors or typography with className.
- **No `space-x-*` or `space-y-*`** — Use `flex` with `gap-*`.
- **Use `size-*` when w/h equal** — `size-10` not `w-10 h-10`.
- **Forms use `FieldGroup` + `Field`** — Never raw `div` with `space-y-*`.
- **Items always inside their Group** — `SelectItem` → `SelectGroup`, `CommandItem` → `CommandGroup`.
- **Dialog, Sheet, Drawer always need a Title** — Required for accessibility.
- **Toast via `sonner`** — Use `toast()` from `sonner`.
- **Use `Separator`** instead of `<hr>` or `<div className="border-t">`.
- **Use `Skeleton`** for loading — no custom `animate-pulse` divs.
- **Use `Badge`** instead of custom styled spans.
- **Icons in `Button` use `data-icon`** — `data-icon="inline-start"` or `data-icon="inline-end"`.
- **Never decode preset codes manually** — pass them directly to CLI.
- **Always run `npx shadcn@latest docs <component>` before using a component** — get docs/examples first.
- **After adding, review files** — check for missing sub-components, wrong imports, incorrect icon library.
- **Check `base` field from `info`** — `radix` uses `asChild`; `base` uses `render`.
- **Check `iconLibrary` from `info`** — never assume `lucide-react`.
- **`isRSC` true → add `"use client"`** to components using hooks or browser APIs.
- **Use `--dry-run` before adding** — preview changes without writing files.
- **Never fetch raw files from GitHub** — always use the CLI.

### coss/ui Component Rules

When using coss components, follow these rules from the coss skill:

- **Use existing primitives and particles first** before inventing custom markup.
- **Prefer composition over custom behavior reimplementation.**
- **Follow coss naming and APIs from docs exactly.**
- **Assume Tailwind CSS v4 conventions.**
- **Do not invent coss APIs** — verify against component docs first.
- **For trigger-based primitives** (Dialog, Menu, Select, Popover, Tooltip), follow the documented trigger/content hierarchy; don't mix patterns across components.
- **Preserve accessibility labels and error semantics.**
- **Prefer styled coss exports** — use `*Primitive` exports only when custom composition requires it.
- **Consult primitive-specific guides** for component invariants and edge cases.
- **For manual install**, include all required dependencies and local component files.

### devl.dev Usage

- devl.dev components are **copy-paste compositions** built on top of coss-ui primitives.
- Always install coss-ui base first: `npx shadcn@latest add @coss/ui`
- All components are single `.tsx` files with full source code available on the site.
- Components are organized by category: Layouts, Forms, Auth, Dashboards, Tables, etc.

## Workflow

1. **Search** — `desnui_search "login form"` to find components across all sources.
2. **Resolve** — `desnui_resolve "dialog"` to see which sources have it.
3. **View** — `desnui_view "dialog-v2"` for details on the coss version.
4. **Install** — `desnui_get_add_command "dialog-v2"` to get the install command.
5. **Check catalog** — `desnui_info` for overall stats and categories.
