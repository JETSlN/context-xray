"""context-xray: ncdu for your AI coding agent's context window."""

from __future__ import annotations

from context_xray.diff import GitDiffError, diff_against_ref
from context_xray.fixer import build_ignore_recommendations
from context_xray.models import (
    ContextBudget,
    DiffReport,
    DuplicateRuleLine,
    FileCategory,
    FileEntry,
    FileTokenDelta,
    IgnoreRecommendation,
    McpServerAudit,
    RuleFileAudit,
    ScanReport,
    WasteItem,
)
from context_xray.scanner import scan_directory
from context_xray.security import redact_data, redact_text, redact_url
from context_xray.tokenizer import count_tokens, count_tokens_heuristic, inspect_file

__version__ = "0.1.0"

__all__ = [
    "ContextBudget",
    "DiffReport",
    "DuplicateRuleLine",
    "FileCategory",
    "FileEntry",
    "FileTokenDelta",
    "GitDiffError",
    "IgnoreRecommendation",
    "McpServerAudit",
    "RuleFileAudit",
    "ScanReport",
    "WasteItem",
    "__version__",
    "build_ignore_recommendations",
    "count_tokens",
    "count_tokens_heuristic",
    "diff_against_ref",
    "inspect_file",
    "redact_data",
    "redact_text",
    "redact_url",
    "scan_directory",
]
