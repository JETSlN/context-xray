# Security Policy

## Security & Privacy Model

`context-xray` is designed from the ground up for safe auditing of sensitive local repositories and AI agent configurations:

- **100% Local, Offline Scanning**: All analysis runs entirely on your local machine. `context-xray` makes zero outbound network requests, sends no telemetry or analytics, and never uploads repository files, rules, or MCP configurations to external services.
- **Strict Secret Redaction**: When auditing MCP server configurations, environment blocks, and AI rules/instructions files, `context-xray` strictly redacts detected secrets, API keys, bearer tokens, and credentials before rendering terminal, JSON, HTML, or SARIF reports. Raw secret values are never echoed into report outputs.
- **Read-Only Analysis**: Scanning commands inspect workspace files without modifying your repository or executing untrusted commands defined inside discovered MCP configurations.

## Supported Versions

| Version | Supported |
| ------- | --------- |
| 0.1.x   | Yes       |

## Reporting a Vulnerability

If you discover a security vulnerability—such as a secret-redaction bypass, path traversal issue, unsafe deserialization, or HTML/report injection—please **do not** open a public GitHub issue.

Instead, report it privately using GitHub Security Advisories:

- https://github.com/azidovex/context-xray/security/advisories/new

Please include:

1. A clear description of the vulnerability and its potential impact.
2. Minimal steps to reproduce (using synthetic/dummy secrets only—never include real credentials).
3. The affected version of `context-xray` and your environment details (OS, Python version).

We aim to acknowledge security reports within 72 hours and will coordinate a fix and disclosure timeline with you.
