# Contributing to context-xray

Thank you for your interest in contributing to **context-xray**! Contributions of all kinds—bug reports, documentation improvements, new analyzers, and code fixes—are welcome.

## Development Setup

`context-xray` uses [uv](https://docs.astral.sh/uv/) for dependency management and virtual environments.

1. Fork and clone the repository:

   ```bash
   git clone https://github.com/azidovex/context-xray.git
   cd context-xray
   ```

2. Install the project and development dependencies:

   ```bash
   uv sync --extra dev
   ```

## Code Quality & Verification

Before opening a pull request, please ensure all linting, formatting, type checking, and tests pass cleanly:

```bash
# Lint and check formatting with Ruff
uv run ruff check .
uv run ruff format --check .

# Strict static type checking with mypy
uv run mypy --strict src tests

# Run the test suite with pytest
uv run pytest
```

To auto-fix formatting or safe lint issues:

```bash
uv run ruff check --fix .
uv run ruff format .
```

## Guidelines

- **Offline-first & privacy-first**: `context-xray` is designed to operate 100% locally offline. Do not introduce network calls, telemetry, or external API dependencies in scanners or analyzers.
- **Secret redaction**: Any output (CLI, JSON, HTML, SARIF) must strictly redact detected secrets, tokens, and credentials. Never log or emit raw secret values.
- **Type annotations**: All new and modified code must pass `mypy --strict`.
- **Tests**: Add or update unit tests in `tests/` covering new behavior and edge cases.
- **Small, focused PRs**: Keep pull requests scoped to a single feature, fix, or refactor, and update documentation or `CHANGELOG.md` when appropriate.

## Pull Request Process

1. Create a feature branch from `main` (e.g. `feat/my-feature` or `fix/issue-description`).
2. Make your changes and verify `ruff`, `mypy --strict`, and `pytest` all pass.
3. Push your branch and open a pull request using the repository's PR template.

## Code of Conduct

All contributors and maintainers are expected to abide by our [Code of Conduct](CODE_OF_CONDUCT.md).
