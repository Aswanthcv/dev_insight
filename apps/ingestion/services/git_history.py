"""Git history capture using GitPython (read-only, bounded)."""
from __future__ import annotations

import logging
from pathlib import Path

from django.conf import settings

logger = logging.getLogger("devinsight.ingestion")


def capture_commits(root: Path, limit: int | None = None) -> tuple[list[dict], str | None]:
    """Return (commit dicts, limitation note).

    Reads history only when a ``.git`` directory is present. Never mutates
    the repository and never checks out or executes anything.
    """
    limit = limit or settings.INGEST_GIT_HISTORY_LIMIT
    if not (root / ".git").exists():
        return [], "No git history in the provided input (no .git directory)."
    try:
        import git
    except ImportError:
        return [], "GitPython is not installed; git history unavailable."

    try:
        repo = git.Repo(str(root), search_parent_directories=False)
        if repo.bare:
            return [], "Repository is bare; git history unavailable."
        commits: list[dict] = []
        for commit in repo.iter_commits(max_count=limit):
            commits.append(
                {
                    "sha": commit.hexsha,
                    "author": str(commit.author)[:200] if commit.author else "",
                    "timestamp": commit.committed_datetime,
                    "subject": (commit.message or "").strip().splitlines()[0][:300]
                    if commit.message else "",
                    "body": "\n".join((commit.message or "").strip().splitlines()[1:])[:2000],
                }
            )
        note = None
        if len(commits) >= limit:
            note = f"Git history truncated to the {limit} most recent commits."
        return commits, note
    except Exception as exc:  # git.exc.GitError and friends
        logger.info("Git history unavailable for %s: %s", root, exc)
        return [], "Git history could not be read from this input."
