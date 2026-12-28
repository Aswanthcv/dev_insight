"""Prepare staged input inside the snapshot's private storage directory.

- ZIP archives are extracted here (re-validating every member).
- Folder uploads are moved into place.
- GitHub repositories are cloned with a subprocess argument array, disabled
  prompt/credential interaction, a shallow history and a hard timeout.

Repository content is never executed.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Callable

from django.conf import settings

from apps.projects.services.ingest_source import (
    IngestionValidationError,
    StagedInput,
)

ProgressFn = Callable[[int, str], None]


def _reject_member(name: str, dest_root: Path) -> Path:
    if not name or name.startswith("/") or name.startswith("\\"):
        raise IngestionValidationError(f"Unsafe path in archive: {name!r}")
    if re.match(r"^[A-Za-z]:", name):
        raise IngestionValidationError(f"Absolute path in archive: {name!r}")
    parts = re.split(r"[\\/]+", name)
    if any(p == ".." for p in parts):
        raise IngestionValidationError(f"Path traversal in archive: {name!r}")
    target = (dest_root / name).resolve()
    if not str(target).startswith(str(dest_root.resolve())):
        raise IngestionValidationError(f"Archive entry escapes root: {name!r}")
    return target


def extract_zip(zip_path: Path, dest: Path, progress: ProgressFn | None = None) -> int:
    """Extract a validated archive into ``dest``, returning file count."""
    dest.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(zip_path) as archive:
        infos = [i for i in archive.infolist() if not i.filename.endswith("/")]
        total_bytes = sum(i.file_size for i in infos) or 1
        done_bytes = 0
        for info in infos:
            target = _reject_member(info.filename, dest)
            mode = info.external_attr >> 16
            if (mode & 0o170000) == 0o120000:
                raise IngestionValidationError(
                    f"Symbolic links are not allowed: {info.filename!r}"
                )
            if info.file_size > settings.INGEST_MAX_FILE_BYTES:
                done_bytes += info.file_size
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, target.open("wb") as out:
                shutil.copyfileobj(src, out, length=64 * 1024)
            done_bytes += info.file_size
            count += 1
            if progress and count % 25 == 0:
                percent = min(99, int(done_bytes / total_bytes * 100))
                progress(percent, f"Extracting files ({count})")
    return count


def move_directory(staged_root: Path, dest: Path,
                   progress: ProgressFn | None = None) -> int:
    """Move a staged folder upload into the snapshot directory."""
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(staged_root, dest)
    count = sum(1 for p in dest.rglob("*") if p.is_file())
    if progress:
        progress(60, f"Staged {count} files")
    return count


def clone_github(url: str, dest: Path,
                 progress: ProgressFn | None = None) -> dict:
    """Shallow-clone a validated public GitHub repository.

    Uses an argument array (no shell), disables credential prompts and
    submodule recursion, and enforces a hard timeout. Returns clone metadata.
    """
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    dest.parent.mkdir(parents=True, exist_ok=True)

    depth = max(1, min(settings.INGEST_GIT_HISTORY_LIMIT, 500))
    command = [
        "git", "clone",
        "--depth", str(depth),
        "--single-branch",
        "--no-recurse-submodules",
        "--quiet",
        "--", url, str(dest),
    ]
    env = dict(os.environ)
    env.update(
        {
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ASKPASS": "echo",
            "GIT_SSH_COMMAND": "ssh -oBatchMode=yes -oStrictHostKeyChecking=accept-new",
            "GIT_CONFIG_NOSYSTEM": "1",
        }
    )
    if progress:
        progress(20, "Cloning repository (shallow)…")
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=settings.INGEST_GIT_TIMEOUT,
            env=env,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        shutil.rmtree(dest, ignore_errors=True)
        raise IngestionValidationError(
            f"Clone timed out after {settings.INGEST_GIT_TIMEOUT}s."
        ) from exc
    except OSError as exc:
        shutil.rmtree(dest, ignore_errors=True)
        raise IngestionValidationError(
            "Git is not available on this server."
        ) from exc

    if result.returncode != 0:
        shutil.rmtree(dest, ignore_errors=True)
        stderr = (result.stderr or "").strip().splitlines()
        detail = stderr[-1] if stderr else "unknown error"
        detail = re.sub(r"https?://\S+", "[url]", detail)[:300]
        raise IngestionValidationError(f"Clone failed: {detail}")

    if progress:
        progress(70, "Clone complete")
    return {"depth": depth, "clone_method": "git-subprocess"}
