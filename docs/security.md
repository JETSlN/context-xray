# Security & Privacy

`context-xray` is built for auditing private repositories and local AI agent configurations without exposing code or credentials.

## 100% Local & Offline

- Zero outbound network requests.
- Zero telemetry, analytics, or crash uploads.
- All tokenization, rule auditing, MCP config parsing, and diffing happen strictly on your local filesystem.

## Read-Only Scanning & OOM Protection

- **No command execution:** MCP configuration files (`.mcp.json`, `.cursor/mcp.json`, `claude_desktop_config.json`, etc.) are parsed statically as JSON. `context-xray` never executes `command` entries or connects to remote MCP URLs.
- **2 MiB per-file read cap:** `inspect_file` reads at most 2 MiB (`2 * 1024 * 1024` bytes) from any single file. Larger files are scaled proportionally from the sampled prefix so 100 MB+ logs or data dumps never cause out-of-memory crashes.
- **Binary sniffing:** The first 8 KiB of each file is inspected for NUL bytes and high non-text control-byte ratios (`> 30%`). Binary files are skipped cleanly.
- **Dry-run by default:** `context-xray fix` never modifies disk unless `--apply` is explicitly passed.

## Strict Secret Redaction

Before any data is rendered to terminal tables, JSON, Markdown, or HTML reports, `context-xray` applies `redact_text`, `redact_url`, and `redact_data`:

- **MCP `env` and `headers` blocks:** Only environment variable **key names** are recorded; all values are replaced with `[REDACTED]`.
- **Known token formats:** OpenAI/Anthropic (`sk-*`), GitHub (`ghp_*`, `gho_*`, `ghu_*`, `ghs_*`, `ghr_*`, `github_pat_*`), AWS (`AKIA*`, `ASIA*`), Google (`AIza*`), Slack (`xox*`), Stripe (`sk_live_*`/`rk_live_*`), Bearer/Basic auth headers, JWTs (`eyJ...`), and PEM private key blocks.
- **URL credentials & query params:** Embedded `user:pass@host` credentials and sensitive query parameters (`api_key`, `key`, `token`, `secret`, `auth`, `password`, `sig`) are replaced with `[REDACTED]`.
- **Key-value assignments:** Inline `api_key=...`, `secret:...`, `password=...`, `authorization:...` patterns in rule files or command args are redacted.

## Reporting a Vulnerability

If you discover a secret-redaction bypass, path traversal issue, or HTML/report injection, please report it privately via [GitHub Security Advisories](https://github.com/azidovex/context-xray/security/advisories/new) instead of opening a public issue.
