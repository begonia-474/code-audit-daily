"""Scan git repositories and extract changed files."""

import os
import subprocess
import logging
from pathlib import Path
from typing import List, Tuple

logger = logging.getLogger(__name__)

CHANGE_LINE_LIMIT = 200


def find_git_repos(root_dir: Path) -> List[Path]:
    """Find all directories containing a .git subdirectory under root_dir."""
    repos = []
    if not root_dir.exists():
        logger.warning("Scan directory does not exist: %s", root_dir)
        return repos

    for entry in root_dir.iterdir():
        if entry.is_dir():
            git_dir = entry / ".git"
            if git_dir.exists():
                repos.append(entry)
    return sorted(repos)


def _run_git(cmd: List[str], repo_path: Path) -> str:
    """Run a git command and return stdout as UTF-8 text."""
    try:
        result = subprocess.run(
            cmd,
            cwd=repo_path,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        if result.returncode != 0:
            logger.error("git command failed in %s: %s", repo_path, result.stderr.strip())
            return ""
        return result.stdout or ""
    except subprocess.TimeoutExpired:
        logger.error("git command timed out in %s: %s", repo_path, " ".join(cmd))
        return ""
    except Exception as e:
        logger.error("git command error in %s: %s", repo_path, e)
        return ""


def get_changed_files(repo_path: Path) -> List[str]:
    """Get list of files changed in the last 24 hours."""
    stdout = _run_git(["git", "diff", "--name-only", "--since=24 hours ago"], repo_path)
    if not stdout:
        return []
    return [f.strip() for f in stdout.splitlines() if f.strip()]


def get_diff_for_file(repo_path: Path, file_path: str) -> str:
    """Get the diff for a specific file in the last 24 hours."""
    return _run_git(["git", "diff", "--since=24 hours ago", "--", file_path], repo_path)


def count_changed_lines(diff_text: str) -> int:
    """Count added/removed lines in a diff (excluding ---/+++ headers)."""
    if not diff_text:
        return 0
    count = 0
    for line in diff_text.splitlines():
        if line.startswith("+") and not line.startswith("+++ "):
            count += 1
        elif line.startswith("-") and not line.startswith("--- "):
            count += 1
    return count


def get_file_content(repo_path: Path, file_path: str, diff_text: str) -> str:
    """Get content to analyze.

    If changed lines <= CHANGE_LINE_LIMIT, return full file content.
    Otherwise return only the diff hunks.
    If file was deleted, return the diff.
    """
    full_path = repo_path / file_path

    if not full_path.exists():
        return diff_text or f"(deleted) {file_path}"

    changed = count_changed_lines(diff_text)
    if changed > CHANGE_LINE_LIMIT:
        return diff_text or f"(no diff content) {file_path}"

    try:
        return full_path.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        logger.warning("Failed to read %s: %s", full_path, e)
        return diff_text or ""


def scan_repo(repo_path: Path) -> List[Tuple[str, str, str]]:
    """Scan a single repo and return list of (file_path, content, diff).

    Returns empty list if no changes.
    """
    changed_files = get_changed_files(repo_path)
    if not changed_files:
        return []

    results = []
    for file_path in changed_files:
        diff_text = get_diff_for_file(repo_path, file_path)
        content = get_file_content(repo_path, file_path, diff_text)
        results.append((file_path, content, diff_text))

    return results


def scan_all(root_dir: Path) -> List[Tuple[Path, List[Tuple[str, str, str]]]]:
    """Scan all repos under root_dir and return results.

    Returns list of (repo_path, [(file_path, content, diff), ...]).
    """
    repos = find_git_repos(root_dir)
    logger.info("Found %d git repositories under %s", len(repos), root_dir)

    all_results = []
    for repo in repos:
        logger.info("Scanning repo: %s", repo.name)
        results = scan_repo(repo)
        if results:
            all_results.append((repo, results))
            logger.info("  -> %d changed files", len(results))
        else:
            logger.info("  -> no changes in last 24 hours")

    return all_results
