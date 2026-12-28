"""Live workspace shell plus the redesigned Overview and Project settings."""
from __future__ import annotations

import html
import json
import re
from datetime import timedelta

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.projects.models import (
    CleanupRecord,
    IngestionJob,
    Project,
    Snapshot,
)

from .helpers import create_project, make_user


class WorkspaceShellTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("owner")
        cls.project, cls.job = create_project(cls.owner)
        cls.other = make_user("other")
        Project.objects.create(
            owner=cls.other,
            name="other-service",
            source_type=Project.SourceType.ZIP,
            status=Project.Status.READY,
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.owner)

    def test_overview_uses_workspace_shell_and_real_navigation(self):
        url = reverse("dashboard:overview", args=[self.project.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="pv-app"')
        self.assertContains(response, 'id="app-sidebar"')
        self.assertContains(response, "css/workspace.css")
        self.assertContains(response, "js/workspace.js")
        self.assertNotContains(response, "Preview mode")
        self.assertNotContains(response, "pv-demo-note")
        self.assertContains(
            response,
            f'href="{reverse("projects:settings", args=[self.project.pk])}"',
        )
        self.assertContains(
            response, f'action="{reverse("accounts:logout")}"'
        )
        self.assertContains(response, 'method="post"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, "Signed in · owner")
        self.assertContains(response, "OW")

    def test_project_switcher_lists_only_own_projects(self):
        response = self.client.get(
            reverse("dashboard:overview", args=[self.project.pk])
        )
        self.assertContains(response, "billing-service")
        self.assertNotContains(response, "other-service")

    def test_project_name_is_escaped_in_workspace_shell(self):
        project = Project.objects.create(
            owner=self.owner,
            name="<b>bold-workspace</b>",
            source_type=Project.SourceType.ZIP,
            status=Project.Status.DRAFT,
        )
        response = self.client.get(
            reverse("dashboard:overview", args=[project.pk])
        )
        body = response.content.decode()
        self.assertNotIn("<b>bold-workspace</b>", body)
        self.assertIn("&lt;b&gt;bold-workspace&lt;/b&gt;", body)

    def test_anonymous_visitor_is_redirected_to_login(self):
        anon = Client()
        for name in ("dashboard:overview", "projects:settings"):
            with self.subTest(page=name):
                response = anon.get(reverse(name, args=[self.project.pk]))
                self.assertEqual(response.status_code, 302)
                self.assertIn("/accounts/login/", response["Location"])


class LiveOverviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("overview-user")
        cls.project, cls.job = create_project(cls.owner)

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.owner)

    def _get(self, project=None):
        project = project or self.project
        return self.client.get(
            reverse("dashboard:overview", args=[project.pk])
        )

    def test_ready_overview_renders_real_snapshot_data(self):
        response = self._get()
        for text in (
            "Language composition",
            "Recent commits",
            "Largest source files",
            "Snapshot provenance",
            "Limitations",
            "Explore this snapshot",
            "billing/invoice.py",
            "Revision 1 is ready",
            "Demo fixture",
        ):
            with self.subTest(text=text):
                self.assertContains(response, text)
        self.assertContains(response, "data-dialog-open=\"reindex-dialog\"")
        self.assertContains(response, 'id="reindex-dialog"')
        self.assertContains(
            response,
            f'action="{reverse("projects:reindex", args=[self.project.pk])}"',
        )
        self.assertContains(
            response,
            f'href="{reverse("digital_twin:explorer", args=[self.project.pk])}"',
        )
        self.assertContains(
            response,
            f'href="{reverse("intelligence:chat", args=[self.project.pk])}"',
        )
        self.assertNotContains(response, "data-job-poll")

    def test_processing_reindex_keeps_active_snapshot_metrics(self):
        project = self.project
        project.status = Project.Status.PROCESSING
        project.save(update_fields=["status", "updated_at"])
        snapshot = Snapshot.objects.create(
            project=project,
            revision=2,
            status=Snapshot.Status.PROCESSING,
        )
        job = IngestionJob.objects.create(
            project=project,
            snapshot=snapshot,
            status=IngestionJob.Status.RUNNING,
            stage=IngestionJob.Stage.RESOLVING,
            progress=52,
            message="Resolving imports",
            started_at=timezone.now(),
            is_reindex=True,
        )

        response = self._get()
        self.assertContains(response, "Revision 2 is being built")
        self.assertContains(response, "Showing numbers from Revision 1")
        self.assertContains(response, "Resolving imports")
        self.assertContains(response, "Language composition")
        self.assertContains(response, "billing/invoice.py")
        self.assertContains(response, 'aria-valuenow="52"')
        self.assertContains(response, 'is-active')
        self.assertContains(response, 'is-done')
        self.assertContains(
            response,
            'data-job-poll="'
            + reverse("projects:job-status", args=[project.pk, job.pk])
            + '"',
        )
        self.assertNotContains(response, 'data-dialog-open="reindex-dialog"')
        self.assertNotContains(response, 'id="reindex-dialog"')

    def test_processing_first_snapshot_shows_pipeline_without_metrics(self):
        project = Project.objects.create(
            owner=self.owner,
            name="brand-new",
            source_type=Project.SourceType.ZIP,
            status=Project.Status.PROCESSING,
        )
        snapshot = Snapshot.objects.create(
            project=project,
            revision=1,
            status=Snapshot.Status.PROCESSING,
        )
        job = IngestionJob.objects.create(
            project=project,
            snapshot=snapshot,
            status=IngestionJob.Status.RUNNING,
            stage=IngestionJob.Stage.PARSING,
            progress=30,
            message="Parsing source files",
            started_at=timezone.now(),
        )

        response = self._get(project)
        self.assertContains(response, "The first snapshot is being built")
        self.assertContains(response, "Parsing source files")
        self.assertContains(response, 'aria-valuenow="30"')
        self.assertContains(
            response,
            'data-job-poll="'
            + reverse("projects:job-status", args=[project.pk, job.pk])
            + '"',
        )
        self.assertNotContains(response, "pv-overview-grid")
        self.assertNotContains(response, "Language composition")
        self.assertNotContains(response, "Snapshot provenance")

    def test_failed_reindex_keeps_active_snapshot_and_offers_retry(self):
        snapshot = Snapshot.objects.create(
            project=self.project,
            revision=2,
            status=Snapshot.Status.FAILED,
            error_summary="Parser crashed on tax.py",
        )
        failed = IngestionJob.objects.create(
            project=self.project,
            snapshot=snapshot,
            status=IngestionJob.Status.FAILED,
            stage=IngestionJob.Stage.FAILED,
            progress=61,
            error_summary="Parser crashed on tax.py",
            attempts=2,
            started_at=timezone.now(),
            finished_at=timezone.now(),
            is_reindex=True,
        )

        response = self._get()
        self.assertContains(response, "Revision 2 failed")
        self.assertContains(response, "Parser crashed on tax.py")
        self.assertContains(response, "Showing numbers from Revision 1")
        self.assertContains(response, "Language composition")
        self.assertContains(response, "Largest source files")
        self.assertContains(response, "Retry stage")
        self.assertContains(
            response,
            f'action="{reverse("projects:job-retry", args=[self.project.pk, failed.pk])}"',
        )
        self.assertNotContains(response, "data-job-poll")
        self.assertNotContains(response, 'id="reindex-dialog"')

    def test_failed_first_snapshot_shows_error_and_retry_without_metrics(self):
        project = Project.objects.create(
            owner=self.owner,
            name="broken-new",
            source_type=Project.SourceType.ZIP,
            status=Project.Status.FAILED,
        )
        snapshot = Snapshot.objects.create(
            project=project,
            revision=1,
            status=Snapshot.Status.FAILED,
            error_summary="No supported files found",
        )
        failed = IngestionJob.objects.create(
            project=project,
            snapshot=snapshot,
            status=IngestionJob.Status.FAILED,
            stage=IngestionJob.Stage.FAILED,
            error_summary="No supported files found",
            attempts=1,
            finished_at=timezone.now(),
        )

        response = self._get(project)
        self.assertContains(response, "Revision 1 failed")
        self.assertContains(response, "No supported files found")
        self.assertContains(
            response,
            f'action="{reverse("projects:job-retry", args=[project.pk, failed.pk])}"',
        )
        self.assertContains(response, 'data-dialog-open="reindex-dialog"')
        self.assertContains(response, 'id="reindex-dialog"')
        self.assertNotContains(response, "pv-overview-grid")
        self.assertNotContains(response, "Language composition")
        self.assertNotContains(response, "Snapshot provenance")

    def test_draft_overview_shows_onboarding_and_links(self):
        project = Project.objects.create(
            owner=self.owner,
            name="empty-draft",
            source_type=Project.SourceType.ZIP,
            status=Project.Status.DRAFT,
        )
        response = self._get(project)
        self.assertContains(response, "No snapshot yet")
        self.assertContains(response, "What happens next")
        self.assertContains(response, "1. Source received")
        self.assertContains(response, "3. Open the workspace")
        self.assertContains(
            response, f'href="{reverse("projects:new")}"'
        )
        self.assertContains(
            response,
            f'href="{reverse("projects:settings", args=[project.pk])}"',
        )
        self.assertNotContains(response, "Snapshot metrics")
        self.assertNotContains(response, 'id="reindex-dialog"')

    def test_superseded_failed_run_does_not_mark_ready_overview_failed(self):
        snapshot = Snapshot.objects.create(
            project=self.project,
            revision=2,
            status=Snapshot.Status.FAILED,
            error_summary="Old failure",
        )
        failed = IngestionJob.objects.create(
            project=self.project,
            snapshot=snapshot,
            status=IngestionJob.Status.FAILED,
            stage=IngestionJob.Stage.FAILED,
            error_summary="Old failure",
            finished_at=timezone.now() - timedelta(hours=1),
        )
        IngestionJob.objects.filter(pk=failed.pk).update(
            created_at=timezone.now() - timedelta(hours=1)
        )
        response = self._get()
        self.assertContains(response, "Revision 1 is ready")
        self.assertNotContains(response, "Retry stage")


class LiveSettingsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("settings-user")
        cls.project, cls.job = create_project(cls.owner)

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.owner)
        self.url = reverse("projects:settings", args=[self.project.pk])

    def test_ready_settings_renders_form_snapshots_history_and_dialogs(self):
        response = self.client.get(self.url)
        for text in (
            "General details",
            "billing-service",
            "Snapshots",
            "rev1",
            "Ingestion history",
            "Succeeded",
            "Analysis limits",
            "Danger zone",
        ):
            with self.subTest(text=text):
                self.assertContains(response, text)
        self.assertContains(response, f'action="{self.url}"')
        self.assertContains(response, 'value="billing-service"')
        self.assertContains(response, "Demo fixture")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'id="reindex-dialog"')
        self.assertContains(
            response,
            f'action="{reverse("projects:reindex", args=[self.project.pk])}"',
        )
        self.assertContains(response, 'id="delete-dialog"')
        self.assertContains(
            response,
            f'action="{reverse("projects:delete", args=[self.project.pk])}"',
        )
        self.assertContains(
            response, f'data-confirm-value="{self.project.name}"'
        )
        self.assertContains(response, "data-confirm-action disabled")

    def test_settings_post_saves_and_shows_success_toast(self):
        response = self.client.post(
            self.url,
            {"name": "billing-core", "description": "Updated description"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.redirect_chain[-1][0], self.url)
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "billing-core")
        self.assertEqual(self.project.description, "Updated description")
        self.assertContains(response, "Project settings saved.")
        self.assertContains(response, "ds-toast--ok")
        self.assertContains(response, 'value="billing-core"')

    def test_settings_post_shows_field_errors_and_keeps_record(self):
        response = self.client.post(
            self.url,
            {"name": "A", "description": "Should not be saved"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Project name must be at least 2 characters.")
        self.assertContains(response, 'aria-invalid="true"')
        self.assertContains(response, "ds-toast--danger")
        self.assertContains(response, "Should not be saved")
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "billing-service")
        self.assertEqual(self.project.description, "Demo fixture")

    def test_settings_requires_csrf_for_real_post(self):
        from django.test import Client as StrictClient

        strict = StrictClient(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        response = strict.post(
            self.url, {"name": "billing-core", "description": "x"}
        )
        self.assertEqual(response.status_code, 403)
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "billing-service")

    def test_settings_while_building_disables_reindex_and_delete(self):
        snapshot = Snapshot.objects.create(
            project=self.project,
            revision=2,
            status=Snapshot.Status.PROCESSING,
        )
        job = IngestionJob.objects.create(
            project=self.project,
            snapshot=snapshot,
            status=IngestionJob.Status.RUNNING,
            stage=IngestionJob.Stage.PARSING,
            progress=40,
            message="Parsing source files",
            started_at=timezone.now(),
            is_reindex=True,
        )

        response = self.client.get(self.url)
        self.assertContains(response, "Building")
        self.assertContains(response, "rev2")
        self.assertContains(response, "re-index")
        self.assertContains(response, "Re-index unavailable.")
        self.assertContains(
            response,
            "A build is already running and Revision 1 stays live until it finishes",
        )
        self.assertContains(response, "Deletion is unavailable while a build is running.")
        self.assertNotContains(response, 'data-dialog-open="reindex-dialog"')
        self.assertNotContains(response, 'id="reindex-dialog"')
        self.assertNotContains(response, 'data-dialog-open="delete-dialog"')
        self.assertNotContains(response, 'id="delete-dialog"')
        self.assertContains(
            response,
            'data-job-poll="'
            + reverse("projects:job-status", args=[self.project.pk, job.pk])
            + '"',
        )

    def test_settings_failed_job_offers_real_retry_form(self):
        snapshot = Snapshot.objects.create(
            project=self.project,
            revision=2,
            status=Snapshot.Status.FAILED,
            error_summary="Embedding provider timed out",
        )
        failed = IngestionJob.objects.create(
            project=self.project,
            snapshot=snapshot,
            status=IngestionJob.Status.FAILED,
            stage=IngestionJob.Stage.EMBEDDING,
            progress=70,
            message="Computing embeddings",
            error_summary="Embedding provider timed out",
            attempts=3,
            finished_at=timezone.now(),
            is_reindex=True,
        )

        response = self.client.get(self.url)
        self.assertContains(response, "rev2")
        self.assertContains(response, "Embedding provider timed out")
        self.assertContains(response, "Previous attempt failed after 3 attempts")
        self.assertContains(response, f'data-dialog-open="retry-dialog-{failed.pk}"')
        self.assertContains(response, f'id="retry-dialog-{failed.pk}"')
        self.assertContains(
            response,
            f'action="{reverse("projects:job-retry", args=[self.project.pk, failed.pk])}"',
        )
        self.assertContains(response, 'id="reindex-dialog"')
        self.assertContains(response, 'id="delete-dialog"')
        self.assertNotContains(response, "data-job-poll")

    def test_settings_lists_cleanup_failures(self):
        CleanupRecord.objects.create(
            project_id=self.project.pk,
            target="storage",
            collection="",
            error="disk busy",
            attempts=2,
        )
        response = self.client.get(self.url)
        self.assertContains(response, "Failed cleanup")
        self.assertContains(response, "disk busy")
        self.assertContains(response, "Storage")
        self.assertContains(response, "tracked")

    def test_settings_draft_project_shows_empty_states(self):
        project = Project.objects.create(
            owner=self.owner,
            name="empty-draft",
            source_type=Project.SourceType.ZIP,
            status=Project.Status.DRAFT,
        )
        url = reverse("projects:settings", args=[project.pk])
        response = self.client.get(url)
        self.assertContains(response, "No snapshots yet")
        self.assertContains(response, "No ingestion runs yet")
        self.assertContains(response, "Re-index unavailable.")
        self.assertContains(response, "Connect a source before re-indexing")
        self.assertNotContains(response, 'data-dialog-open="reindex-dialog"')
        self.assertNotContains(response, 'id="reindex-dialog"')
        self.assertContains(response, 'id="delete-dialog"')

    def test_settings_reindex_dialog_posts_to_real_endpoint(self):
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        page = strict.get(self.url)
        token = strict.cookies["csrftoken"].value
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        self.assertContains(page, f'id="reindex-dialog"')
        response = strict.post(
            reverse("projects:reindex", args=[self.project.pk]),
            {"csrfmiddlewaretoken": token},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"],
            reverse("dashboard:overview", args=[self.project.pk]),
        )


class LivePagesShellTests(TestCase):
    """Every live page renders inside base_workspace.html with the right nav + trail."""

    @classmethod
    def setUpTestData(cls):
        from apps.intelligence.models import ImpactReport
        from apps.memory.models import MemoryEntry

        cls.owner = make_user("shell-user")
        cls.project, cls.job = create_project(cls.owner)
        cls.report = ImpactReport.objects.create(
            snapshot=cls.project.active_snapshot,
            created_by=cls.owner,
            target_kind="file",
            target_key="billing/invoice.py",
            target_label="billing/invoice.py",
            proposed_change="Change Invoice.total to return Decimal",
            findings={"risk": "medium", "direct": [], "transitive": []},
            citations=[
                {
                    "file_path": "billing/invoice.py",
                    "start_line": 10,
                    "end_line": 18,
                    "symbol": "Invoice.total",
                }
            ],
            status=ImpactReport.Status.READY,
        )
        cls.entry = MemoryEntry.objects.create(
            project=cls.project,
            author=cls.owner,
            title="Use service layer",
            decision="Keep billing rules in the service layer.",
            tags="architecture",
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.owner)

    def _assert_workspace_shell(self, response):
        self.assertEqual(response.status_code, 200)
        for needle in (
            'class="pv-app"',
            'id="app-sidebar"',
            "css/ds.css",
            "css/workspace.css",
            "css/playful.css",
            "js/live.js",
            "js/workspace.js",
            "js/shell.js",
        ):
            with self.subTest(needle=needle):
                self.assertContains(response, needle)
        self.assertNotContains(response, "pv-demo-note")
        self.assertNotContains(response, "css/tokens.css")
        self.assertNotContains(response, "js/app.js")

    def test_every_live_page_uses_workspace_shell_and_active_nav(self):
        project = self.project
        cases = [
            ("projects:list", [], f'href="{reverse("projects:list")}" aria-current="page"', "Projects"),
            ("projects:new", [], f'href="{reverse("projects:new")}" aria-current="page"', "Add project"),
            (
                "projects:settings",
                [project.pk],
                f'href="{reverse("projects:settings", args=[project.pk])}" aria-current="page"',
                "Project settings",
            ),
            (
                "dashboard:overview",
                [project.pk],
                f'href="{reverse("dashboard:overview", args=[project.pk])}" aria-current="page"',
                "Overview",
            ),
            (
                "digital_twin:explorer",
                [project.pk],
                f'href="{reverse("digital_twin:explorer", args=[project.pk])}" aria-current="page"',
                "Explorer",
            ),
            (
                "digital_twin:twin",
                [project.pk],
                f'href="{reverse("digital_twin:twin", args=[project.pk])}" aria-current="page"',
                "Digital twin",
            ),
            (
                "digital_twin:architecture",
                [project.pk],
                f'href="{reverse("digital_twin:architecture", args=[project.pk])}" aria-current="page"',
                "Architecture",
            ),
            (
                "intelligence:documentation",
                [project.pk],
                f'href="{reverse("intelligence:documentation", args=[project.pk])}" aria-current="page"',
                "Documentation",
            ),
            (
                "intelligence:impact",
                [project.pk],
                f'href="{reverse("intelligence:impact", args=[project.pk])}" aria-current="page"',
                "Change impact",
            ),
            (
                "intelligence:impact_report",
                [project.pk, self.report.pk],
                f'href="{reverse("intelligence:impact", args=[project.pk])}" aria-current="page"',
                "Impact report",
            ),
            (
                "intelligence:chat",
                [project.pk],
                f'href="{reverse("intelligence:chat", args=[project.pk])}" aria-current="page"',
                "Ask repository",
            ),
            (
                "memory:list",
                [project.pk],
                f'href="{reverse("memory:list", args=[project.pk])}" aria-current="page"',
                "Memory",
            ),
            ("memory:create", [project.pk], f'href="{reverse("memory:list", args=[project.pk])}" aria-current="page"', "Record a decision"),
            ("memory:edit", [project.pk, self.entry.pk], f'href="{reverse("memory:list", args=[project.pk])}" aria-current="page"', "Edit decision"),
            ("memory:detail", [project.pk, self.entry.pk], f'href="{reverse("memory:list", args=[project.pk])}" aria-current="page"', "Use service layer"),
        ]
        for name, args, active_nav, crumb in cases:
            with self.subTest(page=name):
                response = self.client.get(reverse(name, args=args))
                self._assert_workspace_shell(response)
                self.assertContains(response, active_nav)
                self.assertContains(response, crumb)

    def test_memory_forms_keep_named_hooks(self):
        response = self.client.get(reverse("memory:create", args=[self.project.pk]))
        self.assertContains(response, 'id="id_title"')
        self.assertContains(response, 'id="id_decision"')
        self.assertContains(response, 'id="id_rationale"')
        self.assertContains(response, 'id="id_alternatives"')
        self.assertContains(response, 'id="id_tags"')
        self.assertContains(response, "Record a decision")

    def test_documentation_and_report_citation_attributes_are_json(self):
        from apps.intelligence.models import GeneratedDocument

        citations = [
            {
                "file_path": "billing/invoice.py",
                "start_line": 10,
                "end_line": 18,
                "symbol": "Invoice.total",
            }
        ]
        doc = GeneratedDocument.objects.create(
            snapshot=self.project.active_snapshot,
            scope="project",
            scope_label="project",
            title="billing-service — project documentation",
            markdown="## Overview\n\nInvoice total lives in `billing/invoice.py`.",
            citations=citations,
        )
        docs = self.client.get(
            reverse("intelligence:documentation", args=[self.project.pk])
        )
        body = docs.content.decode()
        match = re.search(r'id="doc-body" data-citations="([^"]*)"', body)
        self.assertIsNotNone(match)
        self.assertEqual(
            json.loads(html.unescape(match.group(1))),
            doc.citations,
        )

        report = self.client.get(
            reverse(
                "intelligence:impact_report",
                args=[self.project.pk, self.report.pk],
            )
        )
        report_body = report.content.decode()
        match = re.search(
            r'id="report-citations"[^>]*data-citations="([^"]*)"',
            report_body,
        )
        self.assertIsNotNone(match)
        self.assertEqual(
            json.loads(html.unescape(match.group(1))),
            self.report.citations,
        )

    def test_auth_and_error_pages_use_live_stylesheets_only(self):
        anon = Client()
        login = anon.get(reverse("accounts:login"))
        self.assertEqual(login.status_code, 200)
        for needle in ("Sign in", "css/ds.css", "css/workspace.css", "css/playful.css"):
            self.assertContains(login, needle)
        self.assertNotContains(login, "css/tokens.css")

        register = anon.get(reverse("accounts:register"))
        self.assertEqual(register.status_code, 200)
        for needle in ("Create account", "css/ds.css", "css/workspace.css"):
            self.assertContains(register, needle)
        self.assertNotContains(register, "css/tokens.css")

        not_found = anon.get("/definitely/not/a/real/path/")
        self.assertEqual(not_found.status_code, 404)
        for needle in ("Page not found", "css/ds.css", "css/workspace.css"):
            self.assertContains(not_found, needle, status_code=404)
        self.assertNotContains(not_found, "css/tokens.css", status_code=404)
