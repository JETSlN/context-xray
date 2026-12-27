"""Fast BPE-approximating tokenizer with optional tiktoken exact backend."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

# Never read more than 2 MiB of a single file into memory (prevents OOM on 100MB+ files).
MAX_READ_BYTES: int = 2 * 1024 * 1024
_BINARY_SNIFF_BYTES: int = 8192

# Splits identifiers/words, numbers, punctuation/operator runs, and whitespace runs.
_TOKEN_CHUNK_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+|[^\s\w]+|\s+")


@dataclass(frozen=True, slots=True)
class FileTokenStats:
    """Tokenization result for a single file."""

    size_bytes: int
    tokens: int
    lines: int
    is_binary: bool
    truncated: bool
    text_sample: str | None = None


@lru_cache(maxsize=1)
def _load_tiktoken_encoding() -> Any | None:
    """Attempt to load tiktoken's cl100k_base encoding if installed."""
    try:
        import tiktoken  # type: ignore[import-not-found]
    except ImportError:
        return None
    try:
        return tiktoken.get_encoding("cl100k_base")
    except Exception:
        return None


def is_tiktoken_available() -> bool:
    """Return True if the optional ``tiktoken`` dependency is installed and usable."""
    return _load_tiktoken_encoding() is not None


def get_tokenizer_backend(prefer_exact: bool = False) -> str:
    """Return the active tokenizer backend name (``tiktoken`` or ``heuristic``)."""
    if prefer_exact and is_tiktoken_available():
        return "tiktoken"
    return "heuristic"


def is_binary_bytes(sample: bytes) -> bool:
    """Heuristically detect whether a byte buffer is binary content.

    Checks for NUL bytes and excessive non-text control characters within
    the first 8 KiB of the sample.

    Args:
        sample: Raw bytes read from the beginning of a file.

    Returns:
        True if the content appears to be binary.
    """
    if not sample:
        return False
    head = sample[:_BINARY_SNIFF_BYTES]
    if b"\x00" in head:
        return True

    # Count control bytes excluding common whitespace (\t=9, \n=10, \v=11, \f=12, \r=13, ESC=27).
    control_count = 0
    for byte in head:
        if byte < 32 and byte not in (9, 10, 11, 12, 13, 27):
            control_count += 1
    return (control_count / len(head)) > 0.30


def count_tokens_heuristic(text: str) -> int:
    """Estimate BPE token count using a calibrated zero-dependency heuristic.

    Calibrated to approximate cl100k_base (~3.7-4.0 chars/token on mixed code
    and English prose) while handling identifiers, punctuation, and whitespace
    runs accurately.

    Args:
        text: UTF-8 text to count tokens for.

    Returns:
        Estimated token count (>= 0).
    """
    if not text:
        return 0

    total = 0.0
    for match in _TOKEN_CHUNK_RE.finditer(text):
        chunk = match.group(0)
        length = len(chunk)
        first = chunk[0]
        if first.isspace():
            # Newlines and indentation runs typically merge into 1 token per ~4 chars.
            newlines = chunk.count("\n")
            spaces = length - newlines
            total += newlines * 0.5 + (spaces / 4.0)
        elif first.isdigit():
            # BPE tokenizers usually group digits in chunks of 2-3.
            total += math.ceil(length / 2.8)
        elif first.isalpha() or first == "_":
            if length <= 6:
                total += 1.0
            else:
                # Longer words/identifiers split into ~4.2-char subwords.
                total += 1.0 + (length - 6) / 4.2
        else:
            # Punctuation / code symbols (e.g. "():", "==", "->").
            total += math.ceil(length / 2.2)

    return max(1, round(total))


def count_tokens(text: str, *, use_exact: bool = False) -> int:
    """Count tokens in ``text`` using tiktoken (if enabled & installed) or heuristic.

    Args:
        text: Input string.
        use_exact: When True, use ``tiktoken`` if installed.

    Returns:
        Token count (>= 0).
    """
    if not text:
        return 0
    if use_exact:
        enc = _load_tiktoken_encoding()
        if enc is not None:
            return len(enc.encode(text, disallowed_special=()))
    return count_tokens_heuristic(text)


def inspect_file(
    path: Path,
    *,
    max_bytes: int = MAX_READ_BYTES,
    use_exact: bool = False,
    keep_text: bool = False,
) -> FileTokenStats:
    """Safely inspect a file on disk without risking OOM on huge files.

    If the file exceeds ``max_bytes``, only the first ``max_bytes`` are read and
    the token and line counts are extrapolated proportionally.

    Args:
        path: Path to the file to inspect.
        max_bytes: Maximum bytes to read into memory.
        use_exact: Whether to use tiktoken when installed.
        keep_text: Whether to include the decoded text sample in the result.

    Returns:
        ``FileTokenStats`` describing the file.
    """
    try:
        stat = path.stat()
    except OSError:
        return FileTokenStats(size_bytes=0, tokens=0, lines=0, is_binary=False, truncated=False)

    size_bytes = stat.st_size
    if size_bytes == 0:
        return FileTokenStats(
            size_bytes=0,
            tokens=0,
            lines=0,
            is_binary=False,
            truncated=False,
            text_sample="" if keep_text else None,
        )

    truncated = size_bytes > max_bytes
    read_limit = min(size_bytes, max_bytes)

    try:
        with path.open("rb") as fh:
            raw = fh.read(read_limit)
    except OSError:
        return FileTokenStats(
            size_bytes=size_bytes,
            tokens=0,
            lines=0,
            is_binary=False,
            truncated=False,
        )

    if is_binary_bytes(raw):
        return FileTokenStats(
            size_bytes=size_bytes,
            tokens=0,
            lines=0,
            is_binary=True,
            truncated=truncated,
        )

    text = raw.decode("utf-8", errors="replace")
    sample_tokens = count_tokens(text, use_exact=use_exact)
    sample_lines = text.count("\n") + (1 if text and not text.endswith("\n") else 0)

    if truncated and len(raw) > 0:
        scale = size_bytes / len(raw)
        tokens = round(sample_tokens * scale)
        lines = round(sample_lines * scale)
    else:
        tokens = sample_tokens
        lines = sample_lines

    return FileTokenStats(
        size_bytes=size_bytes,
        tokens=tokens,
        lines=lines,
        is_binary=False,
        truncated=truncated,
        text_sample=text if keep_text else None,
    )
