"""Validation and staging of project input sources.

Repository content is treated as untrusted data: nothing here ever executes
uploaded code, imports its modules or installs its dependencies.

Upload time performs cheap validation and stores the raw input; the ingestion
job performs the heavy extraction/move as a tracked stage.
"""
from __future__ import annotations

import ipaddress
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

from .fsutil import rmtree_best_effort

GITHUB_SEGMENT_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?$")
BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


class IngestionValidationError(Exception):
    """Input rejected before any processing starts."""


def validate_github_url(raw: str) -> str:
    """Accept only plain HTTPS public github.com repository URLs.

    Rejects credentials, ports, query strings, fragments, local paths,
    non-HTTPS schemes and IP/loopback hosts.
    """
    url = (raw or "").strip()
    if not url:
        raise IngestionValidationError("Enter a GitHub repository URL.")
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise IngestionValidationError("Only HTTPS URLs are accepted.")
    if parsed.username or parsed.password:
        raise IngestionValidationError("Credentials in the URL are not allowed.")
    if parsed.port not in (None, 443):
        raise IngestionValidationError("Custom ports are not allowed.")
    if parsed.query or parsed.fragment:
        raise IngestionValidationError("Query strings and fragments are not allowed.")
    host = (parsed.hostname or "").lower()
    if host not in ("github.com", "www.github.com"):
        raise IngestionValidationError("Only repositories on github.com are supported.")
    if host in BLOCKED_HOSTS:
        raise IngestionValidationError("This host is not allowed.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise IngestionValidationError("IP address hosts are not allowed.")
    segments = [s for s in parsed.path.split("/") if s]
    if len(segments) != 2 or not all(GITHUB_SEGMENT_RE.match(s) for s in segments):
        raise IngestionValidationError(
            "URL must look like https://github.com/owner/repository"
        )
    return f"https://github.com/{segments[0]}/{segments[1]}"


@dataclass
class StagedInput:
    """Validated raw input waiting for the ingestion job."""

    source_type: str
    raw_zip: Path | None = None
    root: Path | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def staging_dir(self) -> Path:
        if self.raw_zip is not None:
            return self.raw_zip.parent
        assert self.root is not None
        return self.root.parent


def staging_dir_for(project_id) -> Path:
    path = Path(settings.PRIVATE_ROOT) / "_staging" / str(project_id)
    # Forced: a previous GitHub staging may hold read-only git pack files that
    # plain rmtree() cannot remove, which would mix stale files into the run.
    rmtree_best_effort(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def clear_staging(project_id) -> None:
    rmtree_best_effort(
        Path(settings.PRIVATE_ROOT) / "_staging" / str(project_id)
    )


def _reject_unsafe_member(name: str) -> None:
    if not name or name.startswith("/") or name.startswith("\\"):
        raise IngestionValidationError(f"Unsafe path in archive: {name!r}")
    if re.match(r"^[A-Za-z]:", name):
        raise IngestionValidationError(f"Absolute path in archive: {name!r}")
    parts = re.split(r"[\\/]+", name)
    if any(part == ".." for part in parts):
        raise IngestionValidationError(f"Path traversal in archive: {name!r}")
    if any(part.startswith("~") for part in parts):
        raise IngestionValidationError(f"Unsafe path in archive: {name!r}")


def validate_zip_archive(project_id, uploaded_file) -> StagedInput:
    """Validate a ZIP's central directory and store it in private staging.

    Nothing is extracted at upload time; extraction happens as a tracked job
    stage so large archives show real progress.
    """
    if uploaded_file.size > settings.INGEST_MAX_UPLOAD_BYTES:
        raise IngestionValidationError(
            f"Archive exceeds the "
            f"{settings.INGEST_MAX_UPLOAD_BYTES // (1024 * 1024)} MB upload limit."
        )
    staging = staging_dir_for(project_id)
    zip_path = staging / "upload.zip"
    with zip_path.open("wb") as handle:
        for chunk in uploaded_file.chunks():
            handle.write(chunk)

    warnings: list[str] = []
    try:
        with zipfile.ZipFile(zip_path) as archive:
            infos = archive.infolist()
            if not infos:
                raise IngestionValidationError("The archive is empty.")
            if len(infos) > settings.INGEST_MAX_FILES:
                raise IngestionValidationError(
                    f"Archive contains {len(infos)} entries; the limit is "
                    f"{settings.INGEST_MAX_FILES}."
                )
            expanded = 0
            oversized = 0
            for info in infos:
                name = info.filename
                if name.endswith("/") or not name:
                    continue
                _reject_unsafe_member(name)
                mode = info.external_attr >> 16
                if (mode & 0o170000) == 0o120000:  # symlink
                    raise IngestionValidationError(
                        f"Symbolic links are not allowed in archives: {name!r}"
                    )
                expanded += info.file_size
                if expanded > settings.INGEST_MAX_ARCHIVE_BYTES:
                    raise IngestionValidationError(
                        "Archive expands beyond the allowed size limit."
                    )
                if info.file_size > settings.INGEST_MAX_FILE_BYTES:
                    oversized += 1
            if oversized:
                warnings.append(
                    f"{oversized} oversized file(s) will be skipped "
                    f"(limit {settings.INGEST_MAX_FILE_BYTES // 1024} KB per file)."
                )
    except zipfile.BadZipFile as exc:
        zip_path.unlink(missing_ok=True)
        raise IngestionValidationError(
            "The uploaded file is not a valid ZIP archive."
        ) from exc

    return StagedInput(source_type="zip", raw_zip=zip_path, warnings=warnings)


def validate_directory_upload(project_id, uploaded_files, relative_paths=None) -> StagedInput:
    """Stage files selected through a browser folder input.

    Browsers expose the folder structure through ``webkitRelativePath``; the
    client mirrors those paths into ``relative_paths`` in the same order as
    the uploaded files because Django sanitises uploaded filenames to their
    basename. Paths are re-validated server side before anything is written.
    """
    files = list(uploaded_files)
    if not files:
        raise IngestionValidationError("No files were selected.")
    if len(files) > settings.INGEST_MAX_FILES:
        raise IngestionValidationError(
            f"Folder contains {len(files)} files; the limit is "
            f"{settings.INGEST_MAX_FILES}."
        )
    if relative_paths is not None and len(relative_paths) != len(files):
        raise IngestionValidationError(
            "Folder upload metadata did not match the selected files."
        )
    staging = staging_dir_for(project_id)
    root = staging / "src"
    root.mkdir(parents=True, exist_ok=True)
    root_resolved = root.resolve()
    total = 0
    oversized = 0
    seen_paths: set[str] = set()
    for index, uploaded in enumerate(files):
        raw_rel = (
            relative_paths[index]
            if relative_paths is not None
            else (getattr(uploaded, "name", "") or "")
        )
        rel = str(raw_rel).replace("\\", "/").strip()
        _reject_unsafe_member(rel)
        parts = [part for part in rel.split("/") if part not in ("", ".")]
        if not parts:
            raise IngestionValidationError(f"Unsafe path in upload: {raw_rel!r}")
        normalized = "/".join(parts)
        if normalized in seen_paths:
            raise IngestionValidationError(
                f"Folder upload contains duplicate path: {normalized!r}"
            )
        seen_paths.add(normalized)
        total += uploaded.size
        if total > settings.INGEST_MAX_ARCHIVE_BYTES:
            raise IngestionValidationError("Folder exceeds the expanded size limit.")
        if uploaded.size > settings.INGEST_MAX_FILE_BYTES:
            oversized += 1
            continue
        target = (root / normalized).resolve()
        try:
            target.relative_to(root_resolved)
        except ValueError:
            raise IngestionValidationError(f"Unsafe path in upload: {raw_rel!r}")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("wb") as handle:
            for chunk in uploaded.chunks():
                handle.write(chunk)
    warnings = []
    if oversized:
        warnings.append(
            f"{oversized} oversized file(s) were skipped "
            f"(limit {settings.INGEST_MAX_FILE_BYTES // 1024} KB per file)."
        )
    return StagedInput(source_type="directory", root=root, warnings=warnings)
