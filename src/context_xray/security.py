"""Secret redaction utilities ensuring credentials never leak into outputs."""

from __future__ import annotations

import re
from typing import Any

REDACTED = "[REDACTED]"

# Patterns matching common API keys, tokens, credentials, and secret assignments.
_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    # Anthropic / OpenAI keys
    re.compile(r"(?<![A-Za-z0-9])sk-(?:ant|proj|live|test|svcacct)?-?[A-Za-z0-9_-]{16,}\b"),
    # GitHub tokens
    re.compile(r"(?<![A-Za-z0-9])(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"(?<![A-Za-z0-9])github_pat_[A-Za-z0-9_]{20,}\b"),
    # AWS access keys
    re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    # Google API keys
    re.compile(r"(?<![A-Za-z0-9])AIza[0-9A-Za-z_-]{30,}\b"),
    # Slack tokens
    re.compile(r"(?<![A-Za-z0-9])xox[baprs]-[0-9A-Za-z-]{10,}\b"),
    # Stripe keys
    re.compile(r"(?<![A-Za-z0-9])(?:sk|rk)_(?:live|test)_[0-9A-Za-z]{16,}\b"),
    # Bearer / Basic Authorization headers
    re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}"),
    # JWTs
    re.compile(r"(?<![A-Za-z0-9])eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    # Embedded credentials in URLs (e.g. https://user:pass@host)
    re.compile(
        r"(?i)(https?|postgres(?:ql)?|mysql|redis|mongodb(?:\+srv)?|amqp)://[^/\s:@]+:[^/\s@]+@"
    ),
    # Private key blocks (bounded to prevent quadratic ReDoS on unclosed BEGIN headers)
    re.compile(
        r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]{0,8192}?-----END [A-Z0-9 ]*PRIVATE KEY-----"
    ),
)

_KEY_VALUE_SECRET_RE = re.compile(
    r"(?i)(\b(?:api[_-]?key|secret(?:[_-]?key)?|access[_-]?token|auth[_-]?token|"
    r"refresh[_-]?token|client[_-]?secret|private[_-]?key|password|passwd|pwd|"
    r"bearer|x-api-key|authorization|token)\b\s*[:=]\s*)(['\"]?)([^\s'\",;}{&#]{6,})\2"
)

_SENSITIVE_DICT_KEY_RE = re.compile(
    r"(?i)(secret|token|password|passwd|pwd|api[_-]?key|auth|credential|"
    r"private[_-]?key|access[_-]?key|cookie|session|bearer|signature)"
)

_CONTAINER_SECRET_KEYS: frozenset[str] = frozenset({"env", "headers", "httpheaders"})


def redact_text(text: str) -> str:
    """Redact API keys, tokens, passwords, and embedded URL credentials from text.

    Args:
        text: Arbitrary text that may contain secrets.

    Returns:
        Text with detected secrets replaced by ``[REDACTED]``.
    """
    if not text:
        return text

    result = text
    for pattern in _SECRET_PATTERNS:
        if pattern.groups == 1 and "://" in pattern.pattern:
            result = pattern.sub(rf"\1://{REDACTED}@", result)
        elif pattern.groups == 1:
            result = pattern.sub(rf"\1 {REDACTED}", result)
        else:
            result = pattern.sub(REDACTED, result)

    result = _KEY_VALUE_SECRET_RE.sub(rf"\1\2{REDACTED}\2", result)
    return result


def redact_url(url: str) -> str:
    """Redact credentials and sensitive query parameters from a URL.

    Args:
        url: URL string from an MCP config or rule file.

    Returns:
        Sanitized URL safe for display and reports.
    """
    sanitized = redact_text(url)
    # Also redact query parameters like ?token=... or ?key=...
    return re.sub(
        r"(?i)([?&](?:api[_-]?key|key|token|secret|auth|password|sig)=)[^&#\s]+",
        rf"\1{REDACTED}",
        sanitized,
    )


def redact_data(data: Any) -> Any:
    """Recursively redact secrets from nested dicts, lists, and strings.

    Dictionary keys named ``env`` or ``headers`` have all their values redacted
    while preserving key names so configuration structure remains inspectable.

    Args:
        data: Arbitrary JSON-like Python data structure.

    Returns:
        A deep copy of ``data`` with all sensitive values redacted.
    """
    if isinstance(data, str):
        return redact_text(data)
    if isinstance(data, list):
        return [redact_data(item) for item in data]
    if isinstance(data, tuple):
        return tuple(redact_data(item) for item in data)
    if isinstance(data, dict):
        redacted_dict: dict[Any, Any] = {}
        for key, value in data.items():
            key_str = str(key)
            key_lower = key_str.lower()
            if key_lower in _CONTAINER_SECRET_KEYS and isinstance(value, dict):
                redacted_dict[key] = {k: REDACTED for k in value}
            elif _SENSITIVE_DICT_KEY_RE.search(key_str) and not isinstance(
                value, (dict, list, bool, int, float, type(None))
            ):
                redacted_dict[key] = REDACTED
            else:
                redacted_dict[key] = redact_data(value)
        return redacted_dict
    return data
