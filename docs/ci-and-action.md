# CI & GitHub Action

Prevent lockfiles, generated bundles, or bloated `CLAUDE.md` edits from quietly blowing up your team's AI context window on pull requests.

## GitHub Action

`context-xray` ships with a composite GitHub Action (`action.yml`) that runs `diff` + `check` and posts (or updates) a single sticky PR comment.

```yaml
name: Context Budget

on:
  pull_request:

permissions:
  contents: read
  pull-requests: write

jobs:
  context-xray:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: azidovex/context-xray@v0
        with:
          path: "."
          max-tokens: "180000"
          max-rules-tokens: "4000"
          max-waste-pct: "10"
          fail-on-increase: "false"
          comment: "true"
```

### Action Inputs

| Input | Default | Description |
| :--- | :--- | :--- |
| `path` | `.` | Directory to scan relative to the repository root. |
| `base-ref` | PR base branch | Git ref to diff against (auto-fetches `origin/${GITHUB_BASE_REF}` on PRs). |
| `max-tokens` | `""` | Fail the check if total tokens exceed this budget. |
| `max-rules-tokens` | `""` | Fail the check if AI rule tokens exceed this budget. |
| `max-waste-pct` | `""` | Fail the check if waste percentage (`0`–`100`) exceeds this limit. |
| `fail-on-increase` | `"false"` | Fail the workflow if total tokens increased compared to `base-ref`. |
| `comment` | `"true"` | Post or update a sticky PR comment (`<!-- context-xray-sticky-comment -->`). |
| `version` | `""` | Pin a specific `context-xray` version from PyPI (empty installs latest). |

## Generic CI Usage

In GitLab CI, CircleCI, Buildkite, or pre-commit hooks, invoke `check` and `diff` directly:

```bash
# Enforce hard budgets (exits 1 on violation)
context-xray check \
  --max-tokens 180000 \
  --max-rules-tokens 4000 \
  --max-waste-pct 10

# Diff against main and fail if total tokens grew
context-xray diff origin/main --format markdown --fail-on-increase
```

Both `check` and `diff` also support `--format json` for custom dashboards or downstream automation.
