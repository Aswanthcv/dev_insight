"""Project lifecycle: create, re-index, job polling, retry and deletion."""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.digital_twin.models import SourceFile, Symbol
from apps.intelligence.models import AgentRun, ChatMessage, GeneratedDocument
from apps.memory.models import MemoryEntry
from apps.projects.models import (
    CleanupRecord,
    IngestionJob,
    Project,
    Snapshot,
)
from apps.projects.services.ingest_source import staging_dir_for

from .helpers import create_project, make_user, zip_upload


class ProjectLifecycleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("lifecycle-user")
        cls.project, cls.job = create_project(cls.user)

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def test_new_project_github_hint_is_public_only(self):
        response = self.client.get(reverse("projects:new"))
        self.assertContains(response, "Only public repositories at")
        self.assertContains(response, "download a ZIP and upload it instead")
        self.assertNotContains(
            response, "Credentials are read from environment variables"
        )

    def test_create_from_zip_via_view(self):
        response = self.client.post(
            reverse("projects:new"),
            {
                "name": "second-service",
                "description": "created through the form",
                "source_type": "zip",
                "archive": zip_upload("second.zip"),
            },
        )
        project = Project.objects.get(name="second-service")
        self.assertRedirects(
            response,
            reverse("dashboard:overview", args=[project.pk]),
        )
        self.assertEqual(project.owner, self.user)
        self.assertEqual(project.status, Project.Status.READY)
        self.assertIsNotNone(project.active_snapshot)

    def test_create_from_folder_upload_ingests_all_files_with_paths(self):
        files = [
            SimpleUploadedFile("sample/README.md", b"# Folder sample\n"),
            SimpleUploadedFile("sample/src/__init__.py", b""),
            SimpleUploadedFile("sample/src/app.py", b"def run():\n    return 1\n"),
            SimpleUploadedFile(
                "sample/src/util.py", b"from .app import run\n\ndef helper():\n    return run()\n"
            ),
        ]
        response = self.client.post(
            reverse("projects:new"),
            {
                "name": "folder-service",
                "description": "uploaded folder",
                "source_type": "directory",
                "directory_files": files,
                "directory_paths": json.dumps(
                    ["README.md", "src/__init__.py", "src/app.py", "src/util.py"]
                ),
            },
        )
        project = Project.objects.get(name="folder-service")
        self.assertRedirects(
            response,
            reverse("dashboard:overview", args=[project.pk]),
        )
        self.assertEqual(project.source_type, Project.SourceType.DIRECTORY)
        snapshot = project.active_snapshot
        self.assertIsNotNone(snapshot)
        stored = set(
            SourceFile.objects.filter(snapshot=snapshot).values_list(
                "relative_path", flat=True
            )
        )
        self.assertTrue(
            {"README.md", "src/__init__.py", "src/app.py", "src/util.py"}.issubset(
                stored
            ),
            stored,
        )
        self.assertNotIn("app.py", stored)

    def test_create_from_folder_upload_rejects_unsafe_relative_path(self):
        files = [SimpleUploadedFile("evil.py", b"print('nope')\n")]
        staging_root = Path(settings.PRIVATE_ROOT) / "_staging"
        before = set(staging_root.iterdir()) if staging_root.exists() else set()
        response = self.client.post(
            reverse("projects:new"),
            {
                "name": "evil-folder",
                "source_type": "directory",
                "directory_files": files,
                "directory_paths": json.dumps(["../escape.py"]),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Project.objects.filter(name="evil-folder").exists())
        self.assertContains(response, "Path traversal in archive")
        after = set(staging_root.iterdir()) if staging_root.exists() else set()
        self.assertEqual(after, before)

    def test_create_rejects_traversal_zip(self):
        import io
        import zipfile

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("../escape.txt", b"nope")
        payload = zip_upload("evil.zip", buffer.getvalue())

        response = self.client.post(
            reverse("projects:new"),
            {
                "name": "evil-service",
                "source_type": "zip",
                "archive": payload,
            },
        )
        self.assertFalse(Project.objects.filter(name="evil-service").exists())
        self.assertEqual(response.status_code, 200)

    def test_job_status_endpoint_reports_progress(self):
        url = reverse(
            "projects:job-status", args=[self.project.pk, self.job.pk]
        )
        response = self.client.get(url, headers={"X-Requested-With": "XMLHttpRequest"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], IngestionJob.Status.SUCCEEDED)
        self.assertTrue(payload["is_terminal"])
        self.assertTrue(payload["snapshot_ready"])

    def test_reindex_creates_second_snapshot(self):
        before = Snapshot.objects.filter(project=self.project).count()
        response = self.client.post(
            reverse("projects:reindex", args=[self.project.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Snapshot.objects.filter(project=self.project).count(), before + 1
        )
        self._await_job()
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, Project.Status.READY)
        self.assertEqual(
            Snapshot.objects.filter(project=self.project).count(), before + 1
        )

    def _await_job(self, timeout: float = 60.0):
        """Wait for the background ingestion thread started by the view."""
        import time

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            running = self.project.jobs.filter(
                status__in=[
                    IngestionJob.Status.QUEUED,
                    IngestionJob.Status.RUNNING,
                ]
            ).exists()
            if not running:
                return
            time.sleep(0.1)
        self.fail("ingestion job did not finish in time")

    def test_retry_requeues_failed_job(self):
        self.job.status = IngestionJob.Status.FAILED
        self.job.error_summary = "boom"
        self.job.save(update_fields=["status", "error_summary"])
        response = self.client.post(
            reverse("projects:job-retry", args=[self.project.pk, self.job.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.job.refresh_from_db()
        self.assertIn(
            self.job.status,
            (IngestionJob.Status.QUEUED, IngestionJob.Status.SUCCEEDED),
        )

    def test_delete_removes_rows_and_storage(self):
        project, job = create_project(self.user, name="to-delete")
        storage = Path(settings.PRIVATE_ROOT) / "projects" / str(project.pk)
        self.assertTrue(storage.exists())

        MemoryEntry.objects.create(
            project=project, author=self.user,
            title="Decision", decision="Something decided",
        )
        snapshot_id = project.active_snapshot_id
        file_count = SourceFile.objects.filter(snapshot_id=snapshot_id).count()
        self.assertGreater(file_count, 0)

        response = self.client.post(
            reverse("projects:delete", args=[project.pk]),
            {"confirm": project.name},
        )
        self.assertRedirects(response, reverse("projects:list"))

        self.assertFalse(Project.objects.filter(pk=project.pk).exists())
        self.assertFalse(Snapshot.objects.filter(pk=snapshot_id).exists())
        self.assertFalse(SourceFile.objects.filter(snapshot_id=snapshot_id).exists())
        self.assertFalse(Symbol.objects.filter(snapshot_id=snapshot_id).exists())
        self.assertFalse(IngestionJob.objects.filter(pk=job.pk).exists())
        self.assertFalse(
            MemoryEntry.objects.filter(project_id=project.pk).exists()
        )
        self.assertFalse(storage.exists())

    def test_delete_removes_read_only_files(self):
        """Git pack files are read-only on Windows; deletion must still work.

        A live GitHub clone made ``shutil.rmtree`` raise ``PermissionError
        [WinError 5]`` on ``.git/objects/pack/*``, aborting deletion halfway.
        """
        project, _ = create_project(self.user, name="readonly-delete")
        storage = Path(settings.PRIVATE_ROOT) / "projects" / str(project.pk)
        locked = storage / "snap_1" / ".git" / "objects" / "pack" / "pack.idx"
        locked.parent.mkdir(parents=True)
        locked.write_bytes(b"pack")
        locked.chmod(0o444)

        response = self.client.post(
            reverse("projects:delete", args=[project.pk]),
            {"confirm": project.name},
        )
        self.assertRedirects(response, reverse("projects:list"))
        self.assertFalse(Project.objects.filter(pk=project.pk).exists())
        self.assertFalse(storage.exists())

    def test_storage_cleanup_failure_is_tracked_not_raised(self):
        """A cleanup failure must be recorded, never turned into a 500.

        ``CleanupRecord.collection`` is NOT NULL; passing ``None`` used to
        raise ``IntegrityError`` after the project rows were already gone —
        an orphaned storage directory, no record of it, and an error page.
        """
        project, _ = create_project(self.user, name="cleanup-fail")
        with mock.patch(
            "apps.projects.services.project_service.rmtree_force",
            side_effect=OSError("disk busy"),
        ):
            response = self.client.post(
                reverse("projects:delete", args=[project.pk]),
                {"confirm": project.name},
            )

        self.assertRedirects(response, reverse("projects:list"))
        self.assertFalse(Project.objects.filter(pk=project.pk).exists())
        records = CleanupRecord.objects.filter(
            project_id=project.pk, target="storage"
        )
        self.assertGreaterEqual(records.count(), 1)
        record = records.first()
        self.assertEqual(record.collection, "")
        self.assertFalse(record.resolved)
        self.assertIn("disk busy", record.error)

    def test_staging_dir_for_clears_read_only_leftovers(self):
        staging = Path(settings.PRIVATE_ROOT) / "_staging" / str(self.project.pk)
        leftover = staging / "src" / ".git" / "objects" / "pack" / "pack.idx"
        leftover.parent.mkdir(parents=True)
        leftover.write_bytes(b"pack")
        leftover.chmod(0o444)

        path = staging_dir_for(self.project.pk)
        self.assertEqual(path, staging)
        self.assertTrue(path.exists())
        self.assertFalse(leftover.exists())

    def test_delete_requires_exact_name_confirmation(self):
        response = self.client.post(
            reverse("projects:delete", args=[self.project.pk]),
            {"confirm": "yes"},
        )
        self.assertRedirects(
            response, reverse("projects:settings", args=[self.project.pk])
        )
        self.assertTrue(Project.objects.filter(pk=self.project.pk).exists())

    def test_delete_requires_post(self):
        response = self.client.get(
            reverse("projects:delete", args=[self.project.pk])
        )
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Project.objects.filter(pk=self.project.pk).exists())

    def test_project_list_shows_own_projects_only(self):
        create_project(self.user, name="mine-too")
        other = make_user("other-owner")
        create_project(other, name="not-mine")

        response = self.client.get(reverse("projects:list"))
        self.assertContains(response, "billing-service")
        self.assertContains(response, "mine-too")
        self.assertNotContains(response, "not-mine")

    def test_settings_page_lists_snapshots_and_cleanup(self):
        response = self.client.get(
            reverse("projects:settings", args=[self.project.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "rev1")
        self.assertContains(response, "Re-index")
        self.assertContains(response, "Snapshots")

    def test_spec_route_aliases_are_served(self):
        response = self.client.get("/projects/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "billing-service")

        response = self.client.get("/projects/new/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Add project")

        response = self.client.get(
            f"/projects/{self.project.pk}/settings/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Project settings")

    def test_cleanup_retry_finishes_storage_cleanup(self):
        project, _ = create_project(self.user, name="retry-storage")
        storage = Path(settings.PRIVATE_ROOT) / "projects" / str(project.pk)
        with mock.patch(
            "apps.projects.services.project_service.rmtree_force",
            side_effect=OSError("disk busy"),
        ):
            response = self.client.post(
                reverse("projects:delete", args=[project.pk]),
                {"confirm": project.name},
            )
        self.assertRedirects(response, reverse("projects:list"))
        record = CleanupRecord.objects.filter(
            project_id=project.pk, target="storage"
        ).first()
        self.assertIsNotNone(record)
        self.assertTrue(storage.exists())

        retry = self.client.post(
            reverse("projects:cleanup-retry", args=[record.pk])
        )
        self.assertRedirects(retry, reverse("projects:list"))
        record.refresh_from_db()
        self.assertTrue(record.resolved)
        self.assertIsNotNone(record.resolved_at)
        self.assertGreaterEqual(record.attempts, 2)
        self.assertFalse(storage.exists())

    def test_cleanup_retry_handles_vector_and_records_failure(self):
        project, _ = create_project(self.user, name="retry-vector")
        record = CleanupRecord.objects.create(
            project_id=project.pk,
            owner=self.user,
            target="vector",
            collection="di_snap_retrytest",
            error="vector busy",
        )
        with mock.patch(
            "apps.intelligence.vector_store.LocalVectorStore.delete_collection",
            side_effect=RuntimeError("locked"),
        ):
            response = self.client.post(
                reverse("projects:cleanup-retry", args=[record.pk])
            )
        self.assertEqual(response.status_code, 302)
        record.refresh_from_db()
        self.assertFalse(record.resolved)
        self.assertEqual(record.attempts, 2)
        self.assertIn("locked", record.error)

        self.client.post(
            reverse("projects:cleanup-retry", args=[record.pk])
        )
        record.refresh_from_db()
        self.assertTrue(record.resolved)

    def test_cleanup_retry_database_deletes_rows_and_storage(self):
        project, _ = create_project(self.user, name="retry-db")
        storage = Path(settings.PRIVATE_ROOT) / "projects" / str(project.pk)
        self.assertTrue(storage.exists())
        record = CleanupRecord.objects.create(
            project_id=project.pk,
            owner=self.user,
            target="database",
            error="database locked",
        )
        response = self.client.post(
            reverse("projects:cleanup-retry", args=[record.pk])
        )
        self.assertRedirects(response, reverse("projects:list"))
        record.refresh_from_db()
        self.assertTrue(record.resolved)
        self.assertFalse(Project.objects.filter(pk=project.pk).exists())
        self.assertFalse(storage.exists())

    def test_cleanup_retry_database_keeps_derived_failure_as_new_record(self):
        project, _ = create_project(self.user, name="retry-db-derived")
        record = CleanupRecord.objects.create(
            project_id=project.pk,
            owner=self.user,
            target="database",
            error="database locked",
        )
        with mock.patch(
            "apps.projects.services.project_service.rmtree_force",
            side_effect=OSError("disk busy"),
        ):
            self.client.post(reverse("projects:cleanup-retry", args=[record.pk]))
        record.refresh_from_db()
        self.assertTrue(record.resolved)
        self.assertFalse(Project.objects.filter(pk=project.pk).exists())
        self.assertTrue(
            CleanupRecord.objects.filter(
                project_id=project.pk, target="storage", resolved=False
            ).exists()
        )

    @override_settings(
        LLM_PROVIDER="openai-compatible",
        LLM_BASE_URL="https://llm.example.test/v1",
        LLM_API_KEY="test-key",
        LLM_MODEL="test-model",
    )
    def test_external_llm_provider_notice_is_not_rendered(self):
        for name, args in (
            ("projects:new", []),
            ("digital_twin:explorer", [self.project.pk]),
            ("intelligence:documentation", [self.project.pk]),
            ("intelligence:chat", [self.project.pk]),
            ("intelligence:impact", [self.project.pk]),
        ):
            with self.subTest(page=name):
                response = self.client.get(reverse(name, args=args))
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "pv-provider-banner")
                self.assertNotContains(response, "LLM_BASE_URL")
                self.assertNotContains(response, "retrieved code excerpts")

    def test_cleanup_retry_is_owner_scoped(self):
        other = make_user("cleanup-other")
        record = CleanupRecord.objects.create(
            project_id=self.project.pk,
            target="storage",
            error="disk busy",
        )
        client = Client()
        client.force_login(other)
        response = client.post(
            reverse("projects:cleanup-retry", args=[record.pk])
        )
        self.assertEqual(response.status_code, 404)
        record.refresh_from_db()
        self.assertFalse(record.resolved)

    def test_orphaned_cleanup_is_listed_retryable_and_command_works(self):
        orphan_id = uuid.uuid4()
        storage = Path(settings.PRIVATE_ROOT) / "projects" / str(orphan_id)
        storage.mkdir(parents=True)
        (storage / "leftover.txt").write_text("left behind", encoding="utf-8")
        record = CleanupRecord.objects.create(
            project_id=orphan_id,
            owner=self.user,
            target="storage",
            error="disk busy",
        )
        listing = self.client.get(reverse("projects:list"))
        self.assertContains(listing, "Failed cleanup")
        self.assertContains(listing, "Retry cleanup")
        self.assertContains(listing, str(orphan_id))

        retry = self.client.post(
            reverse("projects:cleanup-retry", args=[record.pk])
        )
        self.assertRedirects(retry, reverse("projects:list"))
        record.refresh_from_db()
        self.assertTrue(record.resolved)
        self.assertFalse(storage.exists())

        from django.core.management import call_command

        second = CleanupRecord.objects.create(
            project_id=uuid.uuid4(),
            target="storage",
            error="still stuck",
        )
        call_command("retry_cleanup", verbosity=0)
        second.refresh_from_db()
        self.assertTrue(second.resolved)


class AgentOutputCleanupTests(TestCase):
    """Derived AI output is scoped to a snapshot and removed with it."""

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("cleanup-user")
        cls.project, cls.job = create_project(cls.user)

    def test_agent_outputs_cascade_with_snapshot(self):
        from apps.intelligence.orchestration import run_agent

        run_agent(
            "documentation", self.user, self.project,
            self.project.active_snapshot, {"scope": "project", "target": ""},
        )
        self.assertTrue(GeneratedDocument.objects.exists())
        self.assertTrue(AgentRun.objects.exists())

        snapshot = self.project.active_snapshot
        snapshot.delete()

        self.assertFalse(GeneratedDocument.objects.exists())
        self.assertFalse(AgentRun.objects.exists())
        self.assertFalse(ChatMessage.objects.exists())
