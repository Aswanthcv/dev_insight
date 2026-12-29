"""Git integration: local-clone mechanics and honest network failure."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from django.test import TestCase

from apps.ingestion.services.pipeline import run_ingestion_job
from apps.ingestion.services.prepare_input import clone_github
from apps.projects.models import IngestionJob, Project, Snapshot
from apps.projects.services import ingest_source

from .helpers import create_project, make_user

GIT_AVAILABLE = shutil.which("git") is not None


def _make_local_repo() -> Path:
    """Create a small local git repository to act as a clone stand-in."""
    root = Path(tempfile.mkdtemp(prefix="di-repo-"))
    (root / "app").mkdir()
    (root / "app" / "main.py").write_text(
        "def main():\n    return 'hello'\n", encoding="utf-8"
    )
    (root / "README.md").write_text("# Local fixture\n", encoding="utf-8")
    commands = [
        ["git", "init", "-q"],
        ["git", "config", "user.email", "dev@example.com"],
        ["git", "config", "user.name", "Dev"],
        ["git", "add", "-A"],
        ["git", "commit", "-q", "-m", "initial"],
    ]
    for command in commands:
        subprocess.run(
            command, cwd=root, check=True, capture_output=True, shell=False
        )
    return root


class CloneTests(TestCase):
    @unittest.skipUnless(GIT_AVAILABLE, "git executable not available")
    def test_clone_github_copies_a_repository(self):
        repo = _make_local_repo()
        parent = Path(tempfile.mkdtemp(prefix="di-clone-"))
        dest = parent / "snapshot"
        try:
            meta = clone_github(str(repo), dest)
            self.assertTrue((dest / "app" / "main.py").exists())
            self.assertTrue((dest / ".git").exists())
            self.assertEqual(meta["clone_method"], "git-subprocess")
        finally:
            shutil.rmtree(parent, ignore_errors=True)
            shutil.rmtree(repo, ignore_errors=True)

    @unittest.skipUnless(GIT_AVAILABLE, "git executable not available")
    def test_clone_failure_raises_and_cleans_up(self):
        parent = Path(tempfile.mkdtemp(prefix="di-clone-fail-"))
        dest = parent / "snapshot"
        try:
            with self.assertRaises(ingest_source.IngestionValidationError) as ctx:
                clone_github("/definitely/not/a/repository", dest)
            self.assertIn("Clone failed", str(ctx.exception))
            self.assertFalse(dest.exists())
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_github_source_requires_https_github_url(self):
        with self.assertRaises(ingest_source.IngestionValidationError):
            ingest_source.validate_github_url("git://github.com/owner/repo")
        with self.assertRaises(ingest_source.IngestionValidationError):
            ingest_source.validate_github_url("https://example.com/owner/repo")

    def test_github_private_or_missing_repo_error_is_actionable(self):
        parent = Path(tempfile.mkdtemp(prefix="di-clone-auth-"))
        dest = parent / "snapshot"
        failure = mock.Mock(
            returncode=128,
            stdout="",
            stderr=(
                "fatal: Authentication failed for "
                "'https://github.com/Aswanthcv/vehicle_damage_detection'"
            ),
        )
        try:
            with mock.patch(
                "apps.ingestion.services.prepare_input.subprocess.run",
                return_value=failure,
            ):
                with self.assertRaises(
                    ingest_source.IngestionValidationError
                ) as ctx:
                    clone_github(
                        "https://github.com/Aswanthcv/vehicle_damage_detection",
                        dest,
                    )
            message = str(ctx.exception)
            self.assertIn("Clone failed", message)
            self.assertIn("not found or private", message)
            self.assertIn("ZIP/folder", message)
            self.assertNotIn("vehicle_damage_detection", message)
            self.assertFalse(dest.exists())
        finally:
            shutil.rmtree(parent, ignore_errors=True)

    def test_github_clone_error_sanitizes_generic_urls(self):
        parent = Path(tempfile.mkdtemp(prefix="di-clone-net-"))
        dest = parent / "snapshot"
        failure = mock.Mock(
            returncode=128,
            stdout="",
            stderr=(
                "fatal: unable to access "
                "'https://github.com/owner/repo/': Could not resolve host"
            ),
        )
        try:
            with mock.patch(
                "apps.ingestion.services.prepare_input.subprocess.run",
                return_value=failure,
            ):
                with self.assertRaises(
                    ingest_source.IngestionValidationError
                ) as ctx:
                    clone_github("https://github.com/owner/repo", dest)
            message = str(ctx.exception)
            self.assertIn("Clone failed", message)
            self.assertNotIn("github.com", message)
            self.assertIn("[url]", message)
        finally:
            shutil.rmtree(parent, ignore_errors=True)


class FailedReindexTests(TestCase):
    """A failed re-index must never destroy the working snapshot."""

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("git-user")
        cls.project, cls.job = create_project(cls.user)
        cls.good_snapshot = cls.project.active_snapshot

    def _start_reindex(self):
        from apps.projects.services import project_service

        return project_service.start_reindex(self.project)

    def test_clone_failure_fails_job_and_keeps_active_snapshot(self):
        # Make the project look GitHub-sourced so stage 1 attempts a clone.
        self.project.source_type = Project.SourceType.GITHUB
        self.project.source_url = "https://github.com/acme/billing"
        self.project.save(update_fields=["source_type", "source_url"])

        job = self._start_reindex()
        self.assertEqual(job.snapshot.revision, self.good_snapshot.revision + 1)

        with mock.patch(
            "apps.ingestion.services.pipeline.clone_github",
            side_effect=ingest_source.IngestionValidationError(
                "Clone failed: network unreachable"
            ),
        ):
            run_ingestion_job(str(job.pk))

        job.refresh_from_db()
        self.project.refresh_from_db()
        failed = Snapshot.objects.get(pk=job.snapshot_id)

        self.assertEqual(job.status, IngestionJob.Status.FAILED)
        self.assertEqual(failed.status, Snapshot.Status.FAILED)
        self.assertIn("network unreachable", job.error_summary)
        # The previous snapshot stays active and the project stays usable.
        self.assertEqual(self.project.active_snapshot_id, self.good_snapshot.pk)
        self.assertEqual(self.project.status, Project.Status.READY)

    def test_missing_source_fails_job_and_keeps_active_snapshot(self):
        job = self._start_reindex()

        with mock.patch(
            "apps.ingestion.services.pipeline._previous_snapshot_source",
            return_value=None,
        ):
            run_ingestion_job(str(job.pk))

        job.refresh_from_db()
        self.project.refresh_from_db()

        self.assertEqual(job.status, IngestionJob.Status.FAILED)
        self.assertIn("original upload is no longer available", job.error_summary)
        self.assertEqual(self.project.active_snapshot_id, self.good_snapshot.pk)
        self.assertEqual(self.project.status, Project.Status.READY)
