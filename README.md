<div align="center">

<h1>desnUI</h1>

<p>
  <strong>Unified MCP server for UI component discovery across shadcn/ui, coss/ui, and devl.dev.</strong>
</p>

![License](https://img.shields.io/badge/license-MIT-blue?style=flat-square)
![Version](https://img.shields.io/badge/version-0.1.0-blue?style=flat-square)

</div>

---

desnUI aggregates **365+ UI components** from three major sources into a single MCP interface. Search once, find everywhere — with automatic deduplication across sources (same-name components get versioned as `-v2`, `-v3` instead of overwriting each other).

## ✨ Features

- **Cross-source search** — fuzzy search across shadcn/ui, coss/ui, and devl.dev in a single call
- **Smart deduplication** — 51 cross-source duplicates automatically versioned (`button` = shadcn, `button-v2` = coss)
- **Source-aware routing** — knows which source fits your project (Radix vs Base UI, Tailwind v3 vs v4)
- **365 components** — 153 shadcn primitives/blocks, 54 coss primitives, 158 devl compositions
- **Zero-config install** — runs via `uvx` with no pip/pipx setup needed
- **Structured catalog** — 25 categories: overlays, inputs, auth, dashboards, charts, settings, and more

## 🚀 Quick Start

### Prerequisites

- [uv](https://docs.astral.sh/uv/) installed
- An MCP-compatible editor (Claude Code, Cursor, VS Code, OpenCode)

### Install

Add to your MCP config (e.g., `.mcp.json`, `opencode.json`):

```json
{
  "mcpServers": {
    "desnui": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Yabuku-xD/desnui", "desnui"]
    }
  }
}
```

For local development:

```json
{
  "mcpServers": {
    "desnui": {
      "command": "uvx",
      "args": ["--from", "/path/to/desnUI", "desnui"]
    }
  }
}
```

## 📖 Usage

### Search for components

```
desnui_search "login form"
→ login (shadcn/ui) — Simple login form
→ login-v2 (coss/ui) — Login page built on Base UI
→ centered-signin (devl.dev) — Centered sign-in form layout
```

### Browse by category

```
desnui_list(categories=["auth"])
→ Lists all auth components: login, signup, onboarding, OTP, reset
```

### Resolve cross-source duplicates

```
desnui_resolve("dialog")
→ dialog (shadcn/ui)  — Radix-based
→ dialog-v2 (coss/ui) — Base UI based
```

## 🛠️ MCP Tools

| Tool | Description |
|------|-------------|
| `desnui_search(query, sources?, categories?, limit?)` | Fuzzy search across all three sources |
| `desnui_list(sources?, categories?, registries?, limit?, offset?)` | Browse by source, category, or registry type |
| `desnui_view(name)` | Component details: description, dependencies, URL, versions |
| `desnui_resolve(name)` | Show all cross-source versions of a component name |
| `desnui_get_add_command(name)` | Get the CLI install command for any component |
| `desnui_info()` | Catalog statistics, categories, deduplication summary |

## 🔗 Sources

| Source | Components | Primitive Library | Install via |
|--------|-----------|-------------------|-------------|
| [shadcn/ui](https://ui.shadcn.com) | 153 (primitives + blocks + charts) | Radix UI + Tailwind v3 | `npx shadcn@latest add` |
| [coss/ui](https://coss.com/ui) | 54 primitives (+ 484 particles) | Base UI + Tailwind v4 | `npx shadcn@latest add @coss/` |
| [devl.dev](https://www.devl.dev) | 158 page-level compositions | Built on coss-ui primitives | Copy-paste source code |

## 🤝 Contributing

1. Fork the repo
2. Create a branch: `git checkout -b feat/your-feature`
3. Make changes, add tests
4. Run tests: `uv run python tests/test_desnui.py`
5. Commit and open a PR

To add new components or update the catalog, edit `src/desnui/catalog.py`.

## ❓ FAQ

**How does deduplication work?**
Three tiers: exact name match (case-insensitive), normalized alias match (kebab-case normalization), and manual mapping overrides. First source by priority gets the bare name; subsequent sources get `-v2`, `-v3`.

**Does this replace the shadcn MCP?**
No. desnUI is a *discovery* layer — it helps you find components across sources. For actual component installation and management, the existing shadcn MCP still handles shadcn items directly. desnUI's `get_add_command` outputs the correct CLI command.

**Can I use shadcn and coss components together?**
Yes. coss uses the same shadcn CLI infrastructure (`npx shadcn@latest add @coss/dialog`). Both can coexist in the same project, though they use different primitives (Radix vs Base UI).

**How do I update the catalog?**
Currently, the catalog is a hardcoded Python module (`catalog.py`). To update, edit the component lists and rebuild. A live sync from upstream sources is planned for a future release.

## 📄 License

[MIT](LICENSE)
