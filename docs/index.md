# context-xray

**`ncdu` for your AI coding agent's context window. See what's eating your tokens in 1 second.**

Your AI coding session starts half-full before you type a single word. Lockfiles, duplicated `CLAUDE.md`/`.cursorrules` instructions, and bloated MCP tool schemas silently consume your 200k window and burn quota. `context-xray` audits your repository offline in under a second and generates optimized ignore files in one command.

## Installation

=== "uvx (no install)"

    ```bash
    uvx context-xray scan
    ```

=== "pip"

    ```bash
    pip install context-xray
    ```

=== "Exact tokenizer (tiktoken)"

    ```bash
    pip install "context-xray[exact]"
    context-xray scan --exact
    ```

Requires **Python 3.11+**.

## Quickstart

```bash
# 1. Inspect context window usage, gauges (128k / 200k / 1M), and top 10 hogs
context-xray scan

# 2. Audit always-loaded AI rule files for bloat and duplicates
context-xray rules

# 3. Audit MCP server configs and estimated tool-schema overhead
context-xray mcp

# 4. Preview and apply .claudeignore / .cursorignore optimizations
context-xray fix
context-xray fix --apply
```

## Real Measured Scan

Scanning a real Python repository (`prompt-test`, 83 files) reveals how quickly a single lockfile blows past a 200k window:

```text
context-xray  prompt-test  Health: 50/100 (D)
Files: 83 scanned (3 skipped)  |  Total: 468,318 tokens  |  Size: 1.4 MB  |  Tokenizer: heuristic

Model Window     Used     Status
Claude (200k)   234.2%   +268,318 OVER
GPT (128k)      365.9%   +340,318 OVER
Gemini (1M)      46.8%    531,682 free

#1  uv.lock  Waste/Lockfiles  271,268 tokens (57.9%)  756.7 KB
```

On `context-xray` itself, `uv.lock` accounts for **127,662 of 169,399 tokens (75.4%)**. Running `context-xray fix --apply` trims total context from **169,399 → 41,737 tokens**.

## Next Steps

- [CLI Reference](cli.md) — every command, flag, output format, and exit code.
- [Rules & MCP Auditing](rules-and-mcp.md) — how rule bloat, duplicate instructions, MCP overhead, and the 0–100 Health Score work.
- [CI & GitHub Action](ci-and-action.md) — enforce context budgets on pull requests with sticky diff comments.
- [Security & Privacy](security.md) — offline guarantees, OOM protection, and secret redaction.
