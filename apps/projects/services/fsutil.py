"""Filesystem helpers shared by the project services."""
from __future__ import annotations

import os
import shutil
import stat
import sys
from pathlib import Path


def rmtree_force(path: Path) -> None:
    """Remove a tree even when files are read-only (Windows).

    Git stores pack files read-only; plain ``shutil.rmtree`` raises
    ``PermissionError [WinError 5]`` on them. That aborted project deletion
    halfway through (leaving source on disk) and could silently leave staging
    directories behind. The handler clears the read-only attribute and retries
    the exact operation that failed; genuine failures still propagate so the
    caller can record them.
    """

    def _writable(func, target, _exc):
        try:
            os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
        except OSError:
            pass  # target may already be gone; let func() decide
        func(target)

    if sys.version_info >= (3, 12):  # onerror is deprecated from 3.12
        shutil.rmtree(path, onexc=_writable)
    else:  # pragma: no cover - Python 3.11 compatibility
        shutil.rmtree(path, onerror=_writable)


def rmtree_best_effort(path: Path) -> bool:
    """Force-remove a tree, swallowing errors. Returns True when it is gone."""
    try:
        if path.exists():
            rmtree_force(path)
        return not path.exists()
    except OSError:
        return False
