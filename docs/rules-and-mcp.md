# Rules & MCP Auditing

## Always-Loaded AI Rule Files

AI coding assistants automatically inject instruction files into every session. `context-xray rules` (and `scan`) detects and audits:

| File / Pattern | AI Tool |
| :--- | :--- |
| `CLAUDE.md` | Claude Code |
| `AGENTS.md` | Agents |
| `.cursorrules` | Cursor |
| `.cursor/rules/*.mdc` | Cursor |
| `.github/copilot-instructions.md` | GitHub Copilot |
| `.windsurfrules` | Windsurf |
| `GEMINI.md` | Gemini |
| `.clinerules` | Cline |

### What Is Flagged

- **Rule bloat:** Any rule file exceeding **2,000 tokens** is flagged as bloated.
- **Cross-file duplicate lines:** Normalized non-trivial instruction lines (`>= 18` characters, ignoring decorative markdown separators) appearing in 2 or more rule files are reported so you can consolidate shared instructions instead of paying twice.

## MCP Server Schema Overhead

Every configured MCP server injects its tool definitions (names, descriptions, JSON schemas) into the model's context before your first prompt. `context-xray mcp` inspects:

- `.mcp.json`
- `mcp.json` (root or nested `*/mcp.json`)
- `.cursor/mcp.json`
- `.vscode/mcp.json`
- `claude_desktop_config.json`

### Overhead Estimation

1. If a server config declares an explicit `tools` list, `context-xray` estimates `len(tools) * 210` tokens.
2. Otherwise, it matches known server profiles (including `github`, `playwright`, `puppeteer`, `firebase`, `linear`, `jira`, `supabase`, `kubernetes`, `notion`, `stripe`, `cloudflare`, `slack`, `sentry`, `docker`, `git`, `filesystem`, `postgres`/`sqlite`, `memory`, `fetch`, `brave`, `context7`).
3. Unknown servers fall back to a conservative default of **8 tools (~1,680 tokens)**.

Servers estimated at **>= 3,500 tokens** emit a high-overhead warning.

!!! note "Zero secret leakage"
    `context-xray` parses MCP JSON statically — it never spawns MCP servers, never executes commands, and redacts all `env` values, `headers`, API keys, and URL credentials. See [Security & Privacy](security.md).

## Waste & Context Hog Detection

Files are automatically classified as `Waste/Lockfiles` when they match:

- **Lockfiles:** `uv.lock`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `Cargo.lock`, `poetry.lock`, `Pipfile.lock`, `composer.lock`, `Gemfile.lock`, `bun.lock`, `bun.lockb`, `flake.lock`.
- **Minified & map assets:** `*.min.js`, `*.min.css`, `*.bundle.js`, `*.chunk.js`, `*.js.map`, `*.css.map`.
- **Generated code:** `*_pb2.py`, `*.pb.go`, `*.generated.*`, `*.g.dart`.
- **Large data dumps:** `.json`, `.csv`, `.tsv`, `.sql`, `.svg`, `.xml`, `.ndjson`, `.jsonl` files with `>= 5,000` tokens or `>= 25,000` bytes.

## Context Health Score (0–100)

Each scan computes a 0–100 score starting from `100`:

- **Waste penalty:** `-min(40, round(waste_pct * 0.8))`
- **Bloated rule files:** `-8` per bloated rule file (up to `-20`)
- **Duplicate rule lines:** `-1` per duplicate line across rule files (up to `-10`)
- **MCP overhead:** `-1` per 1,000 tokens above 5,000 (up to `-20`)
- **Total size:** `-10` if `> 200,000` tokens, or `-5` if `> 128,000` tokens

| Score | Grade |
| :--- | :--- |
| 90–100 | **A** |
| 75–89 | **B** |
| 60–74 | **C** |
| 40–59 | **D** |
| 0–39 | **F** |
