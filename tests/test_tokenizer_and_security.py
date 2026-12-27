"""Tests for tokenizer heuristics, file inspection, and secret redaction security."""

from __future__ import annotations

import copy
import time
from pathlib import Path
from typing import Any

import pytest

from context_xray.security import REDACTED, redact_data, redact_text, redact_url
from context_xray.tokenizer import (
    MAX_READ_BYTES,
    count_tokens,
    count_tokens_heuristic,
    get_tokenizer_backend,
    inspect_file,
    is_binary_bytes,
    is_tiktoken_available,
)


class _FakeEncoding:
    """Minimal tiktoken-like encoding stub for deterministic exact-mode tests."""

    def encode(self, text: str, *, disallowed_special: tuple[str, ...] = ()) -> list[int]:
        del disallowed_special
        return [idx for idx, _ in enumerate(text.split())]


# ---------------------------------------------------------------------------
# Tokenizer tests
# ---------------------------------------------------------------------------


def test_count_tokens_heuristic_empty_and_primitives() -> None:
    """Empty text returns 0; code, prose, unicode, digits, and symbols return sensible counts."""
    assert count_tokens_heuristic("") == 0
    assert count_tokens("") == 0

    prose = "The quick brown fox jumps over the lazy dog near the riverbank."
    prose_tokens = count_tokens_heuristic(prose)
    assert 10 <= prose_tokens <= 22

    code = (
        "def compute_total(items: list[int]) -> int:\n"
        "    total = 0\n"
        "    for item in items:\n"
        "        total += item * 2\n"
        "    return total\n"
    )
    code_tokens = count_tokens_heuristic(code)
    assert 20 <= code_tokens <= 60

    unicode_text = "Hello 世界 🚀🔥 café naïve résumé — 日本語テスト"
    unicode_tokens = count_tokens_heuristic(unicode_text)
    assert unicode_tokens >= 6

    assert count_tokens_heuristic("1234567890") >= 3
    assert count_tokens_heuristic("== != -> ()[]{}") >= 4
    assert count_tokens_heuristic("    \n\n\t   ") >= 1


def test_count_tokens_exact_backend_and_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    """count_tokens uses tiktoken when available and falls back cleanly otherwise."""
    monkeypatch.setattr("context_xray.tokenizer._load_tiktoken_encoding", lambda: _FakeEncoding())
    assert is_tiktoken_available() is True
    assert get_tokenizer_backend(prefer_exact=True) == "tiktoken"
    assert get_tokenizer_backend(prefer_exact=False) == "heuristic"
    assert count_tokens("one two three four", use_exact=True) == 4
    assert count_tokens("one two three four", use_exact=False) == count_tokens_heuristic(
        "one two three four"
    )

    monkeypatch.setattr("context_xray.tokenizer._load_tiktoken_encoding", lambda: None)
    assert is_tiktoken_available() is False
    assert get_tokenizer_backend(prefer_exact=True) == "heuristic"
    assert count_tokens("one two three", use_exact=True) == count_tokens_heuristic("one two three")


def test_is_binary_bytes_detection() -> None:
    """Binary detection flags NUL bytes and high control-byte ratios, not UTF-8 text."""
    assert is_binary_bytes(b"") is False
    assert is_binary_bytes(b"def hello():\n\treturn 'world'\r\n") is False
    assert is_binary_bytes(b"\x1b[31mcolored ANSI text\x1b[0m\n") is False
    assert is_binary_bytes(b"PNG\x89\x00\x00\x00IHDR") is True
    assert is_binary_bytes(bytes([1, 2, 3, 4, 5] * 20)) is True


def test_inspect_file_text_binary_empty_missing(tmp_path: Path) -> None:
    """inspect_file handles normal text, empty files, binaries, and missing paths."""
    missing = inspect_file(tmp_path / "does_not_exist.py")
    assert missing.size_bytes == 0
    assert missing.tokens == 0
    assert missing.is_binary is False

    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("", encoding="utf-8")
    empty_stats = inspect_file(empty_file, keep_text=True)
    assert empty_stats.size_bytes == 0
    assert empty_stats.tokens == 0
    assert empty_stats.lines == 0
    assert empty_stats.text_sample == ""

    py_file = tmp_path / "sample.py"
    py_file.write_text("x = 1\ny = 2", encoding="utf-8")
    py_stats = inspect_file(py_file, keep_text=True)
    assert py_stats.size_bytes == len("x = 1\ny = 2")
    assert py_stats.lines == 2
    assert py_stats.tokens > 0
    assert py_stats.is_binary is False
    assert py_stats.truncated is False
    assert py_stats.text_sample == "x = 1\ny = 2"

    bin_file = tmp_path / "image.png"
    bin_file.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    bin_stats = inspect_file(bin_file)
    assert bin_stats.is_binary is True
    assert bin_stats.tokens == 0
    assert bin_stats.lines == 0


def test_inspect_file_large_file_cap_extrapolation(tmp_path: Path) -> None:
    """Files exceeding MAX_READ_BYTES (2 MiB) are capped and extrapolated without OOM."""
    large_file = tmp_path / "huge.log"
    line = "INFO 2026-01-01 worker=alpha status=ok latency_ms=12\n"
    line_bytes = len(line.encode("utf-8"))
    # Create a ~2.5 MiB file (> MAX_READ_BYTES)
    target_bytes = MAX_READ_BYTES + 512 * 1024
    repeat_count = (target_bytes // line_bytes) + 1
    large_file.write_text(line * repeat_count, encoding="utf-8")

    actual_size = large_file.stat().st_size
    assert actual_size > MAX_READ_BYTES

    t0 = time.perf_counter()
    stats = inspect_file(large_file)
    elapsed = time.perf_counter() - t0

    assert elapsed < 10.0
    assert stats.truncated is True
    assert stats.is_binary is False
    assert stats.size_bytes == actual_size
    # Extrapolated line count should be within ~2% of exact repeat_count
    assert abs(stats.lines - repeat_count) / repeat_count < 0.02
    assert stats.tokens > 100_000

    # Also verify custom small max_bytes cap works proportionally
    small_cap_stats = inspect_file(large_file, max_bytes=4096)
    assert small_cap_stats.truncated is True
    assert abs(small_cap_stats.lines - repeat_count) / repeat_count < 0.05


# ---------------------------------------------------------------------------
# Security / secret redaction tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("label", "secret"),
    [
        ("openai_legacy", "sk-1234567890abcdefghijklmnop"),
        ("openai_proj", "sk-proj-AbCdEfGhIjKlMnOpQrStUvWxYz012345"),
        ("anthropic", "sk-ant-api03-AbCdEfGhIjKlMnOpQrStUvWxYz012345"),
        ("github_classic", "ghp_1234567890abcdefghijklmnopqrstuv"),
        ("github_pat", "github_pat_11ABCDEFG_0123456789abcdefghij"),
        ("aws_access", "AKIAIOSFODNN7EXAMPLE"),
        ("aws_temp", "ASIAIOSFODNN7EXAMPLE"),
        ("google_api", "AIzaSyD-1234567890abcdefghijklmnopqrstuvw"),
        ("slack_bot", "xoxb" + "-1234567890-123456789012-abcdefghijklmnop"),
        ("stripe_live", "sk_" + "live_1234567890abcdefghijklmnop"),
        (
            "jwt",
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
            "eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4ifQ."
            "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c",
        ),
    ],
)
def test_redact_text_known_secret_formats(label: str, secret: str) -> None:
    """All major API key, token, and JWT formats are completely redacted."""
    sample = f"config for {label}: {secret} end"
    redacted = redact_text(sample)
    assert secret not in redacted
    assert REDACTED in redacted


def test_redact_text_bearer_basic_url_privkey_and_kv() -> None:
    """Bearer/Basic headers, URL credentials, private keys, and key=value secrets are redacted."""
    assert redact_text("") == ""

    bearer = redact_text("Bearer super_secret_token_987654")
    assert "super_secret_token_987654" not in bearer
    assert bearer == f"Bearer {REDACTED}"

    auth_header = redact_text("Authorization: Bearer super_secret_token_987654")
    assert "super_secret_token_987654" not in auth_header
    assert REDACTED in auth_header

    basic = redact_text("Basic dXNlcjpwYXNzd29yZA==")
    assert "dXNlcjpwYXNzd29yZA==" not in basic
    assert basic == f"Basic {REDACTED}"

    # Regression: underscore-delimited secrets (e.g. in filenames) must still be redacted.
    underscored = redact_text(
        "backup_sk-1234567890abcdefghijklmnop_ghp_1234567890abcdefghijklmnopqrstuv"
    )
    assert "sk-1234567890abcdefghijklmnop" not in underscored
    assert "ghp_1234567890abcdefghijklmnopqrstuv" not in underscored
    assert REDACTED in underscored

    url_text = redact_text("Connect to postgres://admin:TopSecretPass@db.internal:5432/prod")
    assert "TopSecretPass" not in url_text
    assert "admin:" not in url_text
    assert f"postgres://{REDACTED}@db.internal:5432/prod" in url_text

    priv_key = (
        "-----BEGIN RSA PRIVATE KEY-----\n"
        "MIIEowIBAAKCAQEA1234567890secretkeydata\n"
        "-----END RSA PRIVATE KEY-----"
    )
    redacted_pk = redact_text(priv_key)
    assert "secretkeydata" not in redacted_pk
    assert redacted_pk == REDACTED

    kv = redact_text('api_key="my_super_secret_value" password=hunter2pass')
    assert "my_super_secret_value" not in kv
    assert "hunter2pass" not in kv
    assert kv.count(REDACTED) == 2

    benign = "def add(a: int, b: int) -> int: return a + b"
    assert redact_text(benign) == benign


def test_redact_url_credentials_and_query_params() -> None:
    """redact_url strips embedded user:pass and sensitive query parameter values."""
    raw_url = (
        "https://alice:s3cr3tPass@mcp.example.com/sse"
        "?api_key=xyz987654&token=tok_abcdef123456&mode=fast"
    )
    clean = redact_url(raw_url)
    assert "s3cr3tPass" not in clean
    assert "alice:" not in clean
    assert "xyz987654" not in clean
    assert "tok_abcdef123456" not in clean
    assert "mode=fast" in clean
    assert f"https://{REDACTED}@mcp.example.com/sse" in clean


def test_redact_data_recursive_env_headers_and_sensitive_keys() -> None:
    """redact_data redacts env/headers dicts, sensitive keys, lists, tuples without mutating."""
    payload: dict[str, Any] = {
        "name": "github",
        "env": {
            "GITHUB_TOKEN": "ghp_1234567890abcdefghijklmnopqrstuv",
            "CUSTOM_VAR": "raw-value-must-not-leak",
        },
        "headers": {
            "Authorization": "Bearer topsecret12345678",
            "X-Custom": "also-redacted",
        },
        "httpHeaders": {"X-Api-Key": "secret-header-val"},
        "api_key": "plain-secret-val",
        "token_count": 42,
        "enabled": True,
        "nested": [
            {"password": "my-db-password", "safe": "hello"},
            ("sk-1234567890abcdefghijklmnop", None, 3.14),
        ],
    }
    original_snapshot = copy.deepcopy(payload)
    sanitized = redact_data(payload)

    # Original data must not be mutated.
    assert payload == original_snapshot

    # Container keys preserve key names and redact every value.
    assert sanitized["env"] == {"GITHUB_TOKEN": REDACTED, "CUSTOM_VAR": REDACTED}
    assert sanitized["headers"] == {"Authorization": REDACTED, "X-Custom": REDACTED}
    assert sanitized["httpHeaders"] == {"X-Api-Key": REDACTED}

    # Sensitive scalar keys redacted, non-string scalars preserved.
    assert sanitized["api_key"] == REDACTED
    assert sanitized["token_count"] == 42
    assert sanitized["enabled"] is True

    # Nested lists/tuples redacted properly.
    assert sanitized["nested"][0]["password"] == REDACTED
    assert sanitized["nested"][0]["safe"] == "hello"
    assert sanitized["nested"][1] == (REDACTED, None, 3.14)


def test_redact_text_redos_timing_100kb() -> None:
    """redact_text runs in linear time (<1s) on a 100KB adversarial payload."""
    chunk = (
        "api_key=" + "a" * 80 + " "
        "Bearer " + "B" * 80 + " "
        "https://user@" + "x" * 80 + " "
        "sk-" + "z" * 40 + " "
        "-----BEGIN PRIVATE KEY----- "
    )
    payload = (chunk * ((102_400 // len(chunk)) + 1))[:102_400]
    assert len(payload) == 102_400

    t0 = time.perf_counter()
    result = redact_text(payload)
    elapsed = time.perf_counter() - t0

    assert elapsed < 1.0
    assert REDACTED in result
