"""Git-aware context window diffing against any git ref."""

from __future__ import annotations

import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

from context_xray.models import DiffReport, FileTokenDelta, ScanReport
from context_xray.scanner import scan_directory


class GitDiffError(RuntimeError):
    """Raised when git diffing cannot inspect the requested git ref."""


def _run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[bytes]:
    """Execute a git command in ``root`` and return the completed process."""
    return subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        check=False,
    )


def _export_ref_to_dir(root: Path, git_ref: str, dest: Path) -> bool:
    """Export ``git_ref`` into ``dest`` using git worktree (with git archive fallback).

    Returns:
        True if a git worktree was created (and needs ``git worktree remove``),
        False if ``git archive`` was used instead.
    """
    # Validate ref exists first.
    verify = _run_git(root, ["rev-parse", "--verify", f"{git_ref}^{{commit}}"])
    if verify.returncode != 0:
        stderr = verify.stderr.decode("utf-8", errors="replace").strip()
        msg = f"Invalid git ref '{git_ref}': {stderr or 'commit not found'}"
        raise GitDiffError(msg)

    # Try git archive first: fast, isolated, leaves zero git metadata behind.
    archive = _run_git(root, ["archive", "--format=tar", git_ref])
    if archive.returncode == 0 and archive.stdout:
        tar_path = dest / "_archive.tar"
        tar_path.write_bytes(archive.stdout)
        try:
            with tarfile.open(tar_path, "r") as tf:
                tf.extractall(path=dest, filter="data")
        finally:
            tar_path.unlink(missing_ok=True)
        return False

    # Fallback: detached git worktree.
    worktree = _run_git(root, ["worktree", "add", "--detach", str(dest), git_ref])
    if worktree.returncode != 0:
        stderr = worktree.stderr.decode("utf-8", errors="replace").strip()
        msg = f"Failed to materialize git ref '{git_ref}': {stderr}"
        raise GitDiffError(msg)
    return True


def _compare_reports(
    base_ref: str,
    root: Path,
    before: ScanReport,
    after: ScanReport,
    *,
    top_n: int = 10,
) -> DiffReport:
    """Compute token deltas between a base ``ScanReport`` and current ``ScanReport``."""
    before_map = {entry.path: entry.tokens for entry in before.files}
    after_map = {entry.path: entry.tokens for entry in after.files}
    all_paths = set(before_map) | set(after_map)

    deltas: list[FileTokenDelta] = []
    for path in all_paths:
        tok_before = before_map.get(path, 0)
        tok_after = after_map.get(path, 0)
        delta = tok_after - tok_before
        if delta == 0:
            continue
        if path not in before_map:
            status = "added"
        elif path not in after_map:
            status = "removed"
        else:
            status = "modified"
        deltas.append(
            FileTokenDelta(
                path=path,
                tokens_before=tok_before,
                tokens_after=tok_after,
                delta_tokens=delta,
                status=status,
            )
        )

    growing = sorted(
        (d for d in deltas if d.delta_tokens > 0),
        key=lambda d: d.delta_tokens,
        reverse=True,
    )[:top_n]
    shrinking = sorted(
        (d for d in deltas if d.delta_tokens < 0),
        key=lambda d: d.delta_tokens,
    )[:top_n]

    total_delta = after.total_tokens - before.total_tokens
    delta_pct = (
        round((total_delta / before.total_tokens) * 100.0, 2)
        if before.total_tokens > 0
        else (100.0 if after.total_tokens > 0 else 0.0)
    )

    return DiffReport(
        base_ref=base_ref,
        root_path=str(root.resolve()),
        total_tokens_before=before.total_tokens,
        total_tokens_after=after.total_tokens,
        total_tokens_delta=total_delta,
        total_tokens_delta_pct=delta_pct,
        rules_tokens_before=before.rules_tokens,
        rules_tokens_after=after.rules_tokens,
        rules_tokens_delta=after.rules_tokens - before.rules_tokens,
        mcp_tokens_before=before.mcp_overhead_tokens,
        mcp_tokens_after=after.mcp_overhead_tokens,
        mcp_tokens_delta=after.mcp_overhead_tokens - before.mcp_overhead_tokens,
        waste_tokens_before=before.waste_tokens,
        waste_tokens_after=after.waste_tokens,
        waste_tokens_delta=after.waste_tokens - before.waste_tokens,
        health_score_before=before.health_score,
        health_score_after=after.health_score,
        top_growing_files=growing,
        top_shrinking_files=shrinking,
    )


def diff_against_ref(
    root: Path,
    git_ref: str,
    *,
    include_ignored: bool = False,
    top_n: int = 10,
    use_exact: bool = False,
) -> DiffReport:
    """Compare current working directory context usage against ``git_ref``.

    Uses ``git archive`` (with ``git worktree`` fallback) in a temporary directory
    that is always cleaned up in a ``finally`` block.

    Args:
        root: Path inside a git repository.
        git_ref: Git reference (branch, tag, or commit SHA) to compare against.
        include_ignored: Whether to include ignored files in both scans.
        top_n: Maximum growing/shrinking files to return.
        use_exact: Whether to use tiktoken when installed.

    Returns:
        ``DiffReport`` comparing ``git_ref`` to the current workspace.
    """
    resolved_root = root.resolve()
    tmp_dir = Path(tempfile.mkdtemp(prefix="context-xray-diff-"))
    used_worktree = False
    try:
        used_worktree = _export_ref_to_dir(resolved_root, git_ref, tmp_dir)
        before_report = scan_directory(
            tmp_dir,
            include_ignored=include_ignored,
            top_n=top_n,
            use_exact=use_exact,
        )
        after_report = scan_directory(
            resolved_root,
            include_ignored=include_ignored,
            top_n=top_n,
            use_exact=use_exact,
        )
        return _compare_reports(git_ref, resolved_root, before_report, after_report, top_n=top_n)
    finally:
        if used_worktree:
            _run_git(resolved_root, ["worktree", "remove", "--force", str(tmp_dir)])
        shutil.rmtree(tmp_dir, ignore_errors=True)
