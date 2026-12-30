"""Live workspace shell plus the redesigned Overview and Project settings."""
from __future__ import annotations

import html
import json
import re
from datetime import timedelta
from urllib.parse import urlencode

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
            "Largest source files",
            "billing/invoice.py",
            "Revision 1 is ready",
            "Demo fixture",
        ):
            with self.subTest(text=text):
                self.assertContains(response, text)
        for removed in (
            "Recent commits",
            "Snapshot provenance",
            "Limitations",
            "Explore this snapshot",
        ):
            with self.subTest(removed=removed):
                self.assertNotContains(response, removed)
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
        for needle in (
            "Sign in",
            "pv-auth-lockup",
            "Software intelligence workspace",
            "Static analysis only",
            "css/ds.css",
            "css/workspace.css",
            "css/playful.css",
        ):
            self.assertContains(login, needle)
        self.assertNotContains(login, "css/tokens.css")
        self.assertNotContains(login, "pv-auth-showcase")

        register = anon.get(reverse("accounts:register"))
        self.assertEqual(register.status_code, 200)
        for needle in (
            "Create account",
            "pv-auth-lockup",
            "Software intelligence workspace",
            "Create your workspace",
            "Static analysis only",
            "css/ds.css",
            "css/workspace.css",
        ):
            self.assertContains(register, needle)
        self.assertNotContains(register, "css/tokens.css")
        self.assertNotContains(register, "pv-auth-showcase")

        not_found = anon.get("/definitely/not/a/real/path/")
        self.assertEqual(not_found.status_code, 404)
        for needle in ("Page not found", "css/ds.css", "css/workspace.css"):
            self.assertContains(not_found, needle, status_code=404)
        self.assertNotContains(not_found, "css/tokens.css", status_code=404)


class LiveDigitalTwinParityTests(TestCase):
    """Live Twin, Architecture and Explorer parity features from the demo."""

    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("parity-user")
        cls.project, cls.job = create_project(cls.owner, name="parity-service")

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.owner)

    def _twin_payload(self, response):
        match = re.search(
            r'<script id="twin-data" type="application/json">(.*?)</script>',
            response.content.decode(),
            re.S,
        )
        self.assertIsNotNone(match)
        return json.loads(match.group(1))

    def test_twin_renders_snapshot_summary_tab_counts_and_inspector(self):
        response = self.client.get(reverse("digital_twin:twin", args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        for needle in (
            "pv-twin-meta",
            "Parser coverage",
            "pv-tab__count",
            'id="twin-inspector"',
            "ds-dialog--drawer",
            "data-twin-inspect",
            "js/twin.js",
            "Open in Explorer",
        ):
            with self.subTest(needle=needle):
                self.assertContains(response, needle)

        payload = self._twin_payload(response)
        self.assertTrue(payload["items"])
        first = payload["items"][0]
        self.assertIn("File", first["eyebrow"])
        self.assertTrue(first["facts"])
        self.assertIn("explorer", first["link"]["href"])

        edges = self.client.get(
            reverse("digital_twin:twin", args=[self.project.pk]), {"tab": "edges"}
        )
        edge_items = self._twin_payload(edges)["items"]
        self.assertTrue(edge_items)
        edge_titles = " ".join(s["title"] for s in edge_items[0]["sections"])
        self.assertIn("Evidence", edge_titles)
        self.assertIn("verification", edge_titles.lower())

        commits = self.client.get(
            reverse("digital_twin:twin", args=[self.project.pk]), {"tab": "commits"}
        )
        self.assertContains(commits, "No commits captured for this snapshot")

    def test_architecture_has_legend_filters_zoom_mobile_cards_and_svg_text(self):
        url = reverse("digital_twin:architecture", args=[self.project.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        for needle in (
            'id="arch-filter"',
            'class="edge-type"',
            "pv-legend-count",
            'id="arch-zoom-in"',
            'id="arch-zoom-out"',
            'id="arch-fit"',
            'id="arch-reset"',
            'id="arch-mobile"',
            'id="arch-cards"',
            'id="arch-cards-empty"',
            '<title id="arch-svg-title">',
            '<desc id="arch-svg-desc">',
            'aria-labelledby="arch-svg-title arch-svg-desc"',
            "js/architecture.js",
        ):
            with self.subTest(needle=needle):
                self.assertContains(response, needle)

        for label in ("Nodes", "Links", "file", "symbol", "verified", "unresolved"):
            with self.subTest(legend=label):
                self.assertContains(response, label)

        filtered = self.client.get(url, {"types": "CALLS"})
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.context["selected_types"], ["CALLS"])
        self.assertContains(filtered, 'value="CALLS" checked>')
        self.assertNotContains(filtered, 'value="CONTAINS" checked>')
        self.assertContains(filtered, 'href="?"')
        self.assertContains(filtered, "Clear")

        graph = self.client.get(
            reverse("digital_twin:api-graph", args=[self.project.pk]),
            {"limit": 300},
        )
        self.assertEqual(graph.status_code, 200)
        graph_payload = graph.json()
        self.assertTrue(graph_payload["nodes"])
        self.assertTrue(graph_payload["edges"])
        kinds = {node["kind"] for node in graph_payload["nodes"]}
        self.assertIn("package", kinds)
        legend_total = sum(item["count"] for item in response.context["legend_kinds"])
        self.assertEqual(legend_total, len(graph_payload["nodes"]))

        calls = self.client.get(
            reverse("digital_twin:api-graph", args=[self.project.pk]),
            {"types": "CALLS", "limit": 300},
        ).json()
        self.assertTrue(calls["edges"])
        self.assertEqual({edge["type"] for edge in calls["edges"]}, {"CALLS"})
        self.assertEqual(len(calls["nodes"]), len(graph_payload["nodes"]))

        searched = self.client.get(
            reverse("digital_twin:api-graph", args=[self.project.pk]),
            {"q": "invoice", "limit": 300},
        ).json()
        self.assertTrue(searched["nodes"])
        labels = " ".join(
            f"{n['label']} {n.get('path') or ''}".lower() for n in searched["nodes"]
        )
        self.assertIn("invoice", labels)

    def test_explorer_has_workbench_details_and_primary_explain_hooks(self):
        url = reverse("digital_twin:explorer", args=[self.project.pk])
        plain = self.client.get(url)
        self.assertEqual(plain.status_code, 200)
        for needle in (
            'class="pv-workbench pv-explorer-shell',
            'data-live-explorer',
            'pv-workbench__rail',
            'pv-workbench__main',
            'id="explorer-pane-files"',
            'id="explorer-pane-code"',
            'data-workbench-open',
            'data-workbench-backdrop',
            'data-file-total="',
            'data-icon-sprite',
            'data-detail-toggle',
            'id="explorer-pane-detail"',
            'data-detail-panel',
            'pv-explorer-details',
            'id="explain-result"',
            'js/explain.js',
        ):
            with self.subTest(needle=needle):
                self.assertContains(plain, needle)
        self.assertNotContains(plain, 'data-mobile-pane')
        self.assertNotContains(plain, 'data-explorer-pane=')
        self.assertNotContains(plain, 'id="explorer-pane-label"')
        self.assertNotContains(plain, 'pv-explorer-switch')
        self.assertContains(plain, 'aria-expanded="false"')

        selected = self.client.get(url, {"file": "billing/invoice.py", "line": 10})
        self.assertEqual(selected.status_code, 200)
        selected_body = selected.content.decode()
        for needle in (
            'data-live-explorer',
            'id="explain-btn"',
            'data-kind="file"',
            'data-target="billing/invoice.py"',
            'id="copy-path-btn"',
            'data-copy-path="billing/invoice.py"',
            "js/explorer.js",
            'id="code-view"',
            'data-file-path="billing/invoice.py"',
            'data-line="1"',
            'data-symbol-link',
            'id="L10"',
            "class Invoice",
            "pv-explorer-full",
            'pv-explorer-details',
            'pv-detail-meta',
        ):
            with self.subTest(needle=needle):
                self.assertContains(selected, needle)
        self.assertContains(selected, 'class="pv-code-line code-line is-target')
        # The full-width explanation slot sits before the inline details band
        # and the source reading surface.
        self.assertLess(selected_body.index('id="explain-result"'), selected_body.index('id="explorer-pane-detail"'))
        self.assertLess(selected_body.index('id="explorer-pane-detail"'), selected_body.index('id="code-view"'))


class LiveDocumentationParityTests(TestCase):
    """Documentation Centre library, TOC and real dialog generation parity."""

    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("docs-parity")
        cls.project, cls.job = create_project(cls.owner, name="docs-service")

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.owner)

    def _url(self):
        return reverse("intelligence:documentation", args=[self.project.pk])

    def _create_doc(self, **overrides):
        from apps.intelligence.models import GeneratedDocument

        values = {
            "snapshot": self.project.active_snapshot,
            "scope": "project",
            "scope_label": "Whole project",
            "title": "docs-service — project documentation",
            "markdown": (
                "## Overview\n\nService overview.\n\n"
                "### Details & notes\n\nMore detail.\n"
            ),
            "citations": [
                {
                    "file_path": "billing/invoice.py",
                    "start_line": 10,
                    "end_line": 18,
                    "symbol": "Invoice.total",
                }
            ],
            "status": GeneratedDocument.Status.READY,
        }
        values.update(overrides)
        return GeneratedDocument.objects.create(**values)

    def test_library_groups_search_counts_and_dialog_hooks(self):
        project_doc = self._create_doc()
        file_doc = self._create_doc(
            scope="file:billing/invoice.py",
            scope_label="billing/invoice.py",
            title="billing/invoice.py — module documentation",
            markdown="# billing/invoice.py\n\n## Symbols\n\nInvoice helpers.\n",
            citations=[
                {
                    "file_path": "billing/invoice.py",
                    "start_line": 12,
                    "end_line": 24,
                    "symbol": "Invoice",
                },
                {
                    "file_path": "billing/tax.py",
                    "start_line": 36,
                    "end_line": 42,
                    "symbol": "calculate_tax",
                },
            ],
        )
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)
        for needle in (
            'data-doc-root',
            'id="doc-search"',
            'data-doc-search',
            'data-doc-count',
            "Showing 2 of 2 documents",
            'data-doc-group="project"',
            'data-doc-group="file"',
            'data-doc-select="%s"' % project_doc.pk,
            'data-doc-select="%s"' % file_doc.pk,
            'data-doc-panel="%s"' % file_doc.pk,
            'aria-current="true"',
            "No documents match that search",
            "data-doc-search-clear",
            "Clear search",
            'id="doc-generate-dialog"',
            'data-dialog-open="doc-generate-dialog"',
            'data-doc-generate-new',
            'id="doc-generate-form"',
            'method="post"',
            'name="csrfmiddlewaretoken"',
            'name="action" value="generate"',
            'name="scope" value="file"',
            'id="doc-target-file"',
            'id="doc-target-symbol"',
            "data-doc-generate-submit",
            'data-doc-regenerate="%s"' % file_doc.pk,
            "Download .md",
            'data-doc-revision="rev1"',
            "js/documentation.js",
            "js/citations.js",
        ):
            with self.subTest(needle=needle):
                self.assertContains(response, needle)

        body = response.content.decode()
        self.assertIn(
            'data-citations="',
            body,
        )
        self.assertIn('data-doc-body', body)
        self.assertIn('data-project="%s"' % self.project.pk, body)
        self.assertIn("js/explain.js", body)
        self.assertIn('class="pv-doc-page"', body)
        self.assertIn('class="pv-doc-nav"', body)
        self.assertNotIn("pv-doc-toc-bar", body)
        self.assertNotIn("On this page", body)
        self.assertIn('data-doc-explain-result', body)
        # Documentation no longer carries the removed Citation map/aside; the
        # inline citation chips remain the citation UX.
        self.assertNotIn('id="citation-map"', body)
        self.assertNotIn('data-citation-map', body)
        self.assertNotIn('pv-doc-aside', body)
        self.assertNotIn('pv-doc-layout', body)

        # Search data covers titles, targets, citations and document content.
        file_search = re.search(
            r'data-doc-select="%s"[^>]*data-doc-search="([^"]*)"' % file_doc.pk,
            body,
        )
        self.assertIsNotNone(file_search)
        search_blob = html.unescape(file_search.group(1))
        for term in ("billing/invoice.py", "symbols", "calculate_tax", "invoice helpers"):
            self.assertIn(term, search_blob)

        # Headings keep unique anchors, but the in-page quick-jump TOC is gone.
        self.assertIn('id="doc-%s-overview"' % project_doc.pk, body)
        self.assertNotIn('href="#doc-%s-overview"' % project_doc.pk, body)
        self.assertIn('id="doc-%s-symbols"' % file_doc.pk, body)
        self.assertNotIn('href="#doc-%s-symbols"' % file_doc.pk, body)

        # Target and citation deep links are real and encoded.
        target_href = reverse(
            "digital_twin:explorer", args=[self.project.pk]
        ) + "?" + urlencode({"file": "billing/invoice.py"})
        self.assertContains(response, html.escape(target_href))
        self.assertContains(response, "Open target in Explorer")
        self.assertContains(response, "<strong>2</strong> generated documents")
        self.assertContains(response, "<strong>3</strong> validated citations")

    def test_document_query_selection_and_failed_state(self):
        from apps.intelligence.models import GeneratedDocument

        project_doc = self._create_doc()
        file_doc = self._create_doc(
            scope="file:billing/invoice.py",
            scope_label="billing/invoice.py",
            title="billing/invoice.py — module documentation",
            markdown="# billing/invoice.py\n\n## Symbols\n\nInvoice helpers.\n",
        )
        failed = self._create_doc(
            scope="symbol:Invoice.total",
            scope_label="Invoice.total",
            title="Invoice.total — symbol documentation",
            markdown="",
            citations=[],
            status=GeneratedDocument.Status.FAILED,
            error_summary="The provider timed out before drafting.",
        )

        plain = self.client.get(self._url())
        self.assertEqual(plain.status_code, 200)
        plain_body = plain.content.decode()
        project_tag = re.search(
            r'<div class="pv-doc-panel" data-doc-panel="%s"[^>]*>' % project_doc.pk,
            plain_body,
        )
        self.assertIsNotNone(project_tag)
        self.assertNotIn(" hidden", project_tag.group(0))
        file_tag = re.search(
            r'<div class="pv-doc-panel" data-doc-panel="%s"[^>]*>' % file_doc.pk,
            plain_body,
        )
        self.assertIsNotNone(file_tag)
        self.assertIn(" hidden", file_tag.group(0))

        chosen = self.client.get(self._url(), {"doc": str(file_doc.pk)})
        chosen_body = chosen.content.decode()
        file_tag = re.search(
            r'<div class="pv-doc-panel" data-doc-panel="%s"[^>]*>' % file_doc.pk,
            chosen_body,
        )
        self.assertIsNotNone(file_tag)
        self.assertNotIn(" hidden", file_tag.group(0))
        self.assertIn(
            'class="markdown pv-markdown" id="doc-body" data-citations=',
            chosen_body,
        )

        failed_body = self.client.get(self._url(), {"doc": str(failed.pk)}).content.decode()
        self.assertIn("The provider timed out before drafting.", failed_body)
        self.assertIn("ds-badge--danger", failed_body)
        self.assertIn(">Failed</span>", failed_body)
        self.assertIn("No markdown was produced for this document", failed_body)

    def test_generate_and_regenerate_dialog_posts_create_real_documents(self):
        from apps.intelligence.models import GeneratedDocument

        url = self._url()
        generated = self.client.post(
            url,
            {"action": "generate", "scope": "file", "target": "billing/invoice.py"},
        )
        self.assertEqual(generated.status_code, 302)
        self.assertIn(url + "?doc=", generated["Location"])
        doc = GeneratedDocument.objects.get(
            snapshot=self.project.active_snapshot,
            scope="file:billing/invoice.py",
        )
        self.assertIn(str(doc.pk), generated["Location"])
        page = self.client.get(generated["Location"])
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "billing/invoice.py — module documentation")
        self.assertContains(page, "Generated documentation")

        regenerated = self.client.post(
            url,
            {
                "action": "regenerate",
                "scope": "file",
                "target": "billing/invoice.py",
            },
        )
        self.assertEqual(regenerated.status_code, 302)
        self.assertEqual(
            GeneratedDocument.objects.filter(
                snapshot=self.project.active_snapshot,
                scope="file:billing/invoice.py",
            ).count(),
            1,
        )

        invalid = self.client.post(
            url,
            {"action": "generate", "scope": "file", "target": "missing/file.py"},
            follow=True,
        )
        self.assertContains(invalid, "That file is not part of this snapshot.")
        self.assertFalse(
            GeneratedDocument.objects.filter(
                snapshot=self.project.active_snapshot, scope="file:missing/file.py"
            ).exists()
        )

    def test_api_scope_available_when_route_nodes_exist_and_generates(self):
        from apps.digital_twin.models import GraphNode
        from apps.intelligence.models import GeneratedDocument

        GraphNode.objects.create(
            snapshot=self.project.active_snapshot,
            node_key="symbol:route-test",
            kind="route",
            label="GET /invoices/",
            path="billing/urls.py",
            meta={
                "defined_in": "billing/urls.py",
                "line": 9,
                "method": "GET",
                "target": "billing.api.get_invoice",
            },
        )
        response = self.client.get(self._url())
        self.assertContains(response, 'name="scope" value="api"')
        self.assertContains(response, "API reference")

        generated = self.client.post(
            self._url(),
            {"action": "generate", "scope": "api", "target": ""},
        )
        self.assertEqual(generated.status_code, 302)
        doc = GeneratedDocument.objects.get(
            snapshot=self.project.active_snapshot, scope="api"
        )
        self.assertEqual(doc.scope_label, "API reference")
        self.assertIn("GET /invoices/", doc.markdown)
        page = self.client.get(generated["Location"])
        self.assertContains(page, "API reference")
        self.assertContains(page, "GET /invoices/")

    def test_file_and_symbol_documents_offer_code_understanding_explain(self):
        file_doc = self._create_doc(
            scope="file:billing/invoice.py",
            scope_label="billing/invoice.py",
            title="billing/invoice.py — module documentation",
            markdown="# billing/invoice.py\n\nHelpers.\n",
        )
        symbol_doc = self._create_doc(
            scope="symbol:Invoice.total",
            scope_label="Invoice.total",
            title="Invoice.total — symbol documentation",
            markdown="# Invoice.total\n\nTotal helper.\n",
        )
        response = self.client.get(self._url(), {"doc": str(file_doc.pk)})
        self.assertEqual(response.status_code, 200)
        explain_url = reverse("intelligence:api-explain", args=[self.project.pk])
        self.assertContains(response, "data-doc-explain")
        self.assertContains(response, 'data-url="%s"' % explain_url)
        self.assertContains(response, 'data-kind="file"')
        self.assertContains(response, 'data-target="billing/invoice.py"')
        self.assertContains(response, "data-doc-explain-result")

        response = self.client.get(self._url(), {"doc": str(symbol_doc.pk)})
        self.assertContains(response, 'data-kind="symbol"')
        self.assertContains(response, 'data-target="Invoice.total"')

        ajax = self.client.post(
            explain_url,
            data=json.dumps({"kind": "file", "target": "billing/invoice.py"}),
            content_type="application/json",
        )
        self.assertEqual(ajax.status_code, 200)
        payload = ajax.json()
        self.assertIn(payload["status"], ("ok", "insufficient_evidence"))
        self.assertTrue(payload["explanation"])
        self.assertTrue(payload["citations"])

    def test_no_snapshot_and_empty_snapshot_states(self):
        from apps.projects.models import Project

        draft = Project.objects.create(
            owner=self.owner,
            name="docs-draft",
            source_type=Project.SourceType.ZIP,
            status=Project.Status.DRAFT,
        )
        draft_response = self.client.get(
            reverse("intelligence:documentation", args=[draft.pk])
        )
        self.assertEqual(draft_response.status_code, 200)
        self.assertContains(draft_response, "No active snapshot")
        self.assertContains(draft_response, "Open project settings")
        self.assertNotContains(draft_response, "data-doc-root")

        empty = self.client.get(self._url())
        self.assertEqual(empty.status_code, 200)
        self.assertContains(empty, "Showing 0 of 0 documents")
        self.assertContains(empty, "No documentation yet")
        self.assertContains(empty, 'id="doc-generate-dialog"')


class LiveImpactParityTests(TestCase):
    """Live Change Impact compose, saved-report tabs and truthful report details."""

    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("impact-parity")
        cls.project, cls.job = create_project(cls.owner, name="impact-service")
        from apps.intelligence.orchestration import run_agent

        result = run_agent(
            "change_impact",
            cls.owner,
            cls.project,
            cls.project.active_snapshot,
            {
                "target_kind": "symbol",
                "target_key": "billing.tax.apply_tax",
                "proposed_change": "Return Decimal from apply_tax in every branch",
                "depth": "3",
            },
        )
        cls.symbol_report_id = result.data["report_id"]
        from apps.intelligence.models import ImpactReport

        cls.symbol_report = ImpactReport.objects.get(pk=cls.symbol_report_id)

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.owner)

    def _url(self):
        return reverse("intelligence:impact", args=[self.project.pk])

    def _report_url(self, report=None):
        report = report or self.symbol_report
        return reverse(
            "intelligence:impact_report",
            args=[self.project.pk, report.pk],
        )

    def test_compose_hooks_examples_and_real_snapshot_targets(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)
        for needle in (
            "data-impact-root",
            'id="impact-form"',
            "data-impact-form",
            'data-impact-kind="file"',
            'data-impact-kind="symbol"',
            "data-impact-target",
            "data-impact-target-hint",
            "data-impact-change",
            "data-impact-depth",
            "data-impact-status",
            'id="impact-file-options"',
            'id="impact-symbol-options"',
            'data-impact-report-tab="%s"' % self.symbol_report.pk,
            'data-impact-report-panel="%s"' % self.symbol_report.pk,
            'data-impact-sample="%s"' % self.symbol_report.pk,
            'data-sample-kind="symbol"',
            'data-sample-value="billing.tax.apply_tax"',
            'data-sample-change="Return Decimal from apply_tax in every branch"',
            'id="impact-data"',
            "js/impact.js",
            'name="csrfmiddlewaretoken"',
        ):
            with self.subTest(needle=needle):
                self.assertContains(response, needle)

        body = response.content.decode()
        self.assertIn('<option value="billing/tax.py">', body)
        self.assertIn('<option value="billing.tax.apply_tax">', body)
        # Demo fixture report ids must never leak into the live workspace.
        self.assertNotIn("impact-tax-file", body)
        self.assertNotIn("impact-calculate-total", body)
        self.assertContains(response, "rev1")
        self.assertContains(response, "<strong>1</strong> report")

        match = re.search(
            r'<script id="impact-data" type="application/json">(.*?)</script>',
            body,
            re.S,
        )
        self.assertIsNotNone(match)
        payload = json.loads(match.group(1))
        self.assertEqual(payload["defaultReportId"], str(self.symbol_report.pk))
        self.assertEqual(payload["defaultKind"], "symbol")
        self.assertEqual(payload["reports"][0]["target"]["key"], "billing.tax.apply_tax")
        self.assertEqual(payload["samples"][0]["reportId"], str(self.symbol_report.pk))
        self.assertIn("billing/tax.py", payload["targetOptions"]["file"])
        self.assertIn("billing.tax.apply_tax", payload["targetOptions"]["symbol"])

    def test_report_query_selection_and_truthful_derived_details(self):
        from apps.intelligence.orchestration import run_agent
        from apps.intelligence.models import ImpactReport

        result = run_agent(
            "change_impact",
            self.owner,
            self.project,
            self.project.active_snapshot,
            {
                "target_kind": "file",
                "target_key": "billing/tax.py",
                "proposed_change": "Add a 5% regional rate for IE and raise on unknown regions",
                "depth": "2",
            },
        )
        file_report = ImpactReport.objects.get(pk=result.data["report_id"])

        response = self.client.get(self._url(), {"report": str(file_report.pk)})
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        tabs = re.findall(r'data-impact-report-tab="([^"]+)"', body)
        self.assertEqual(
            tabs,
            [str(file_report.pk), str(self.symbol_report.pk)],
        )
        file_panel = re.search(
            r'<article[^>]*data-impact-report-panel="%s"[^>]*>' % file_report.pk,
            body,
        )
        symbol_panel = re.search(
            r'<article[^>]*data-impact-report-panel="%s"[^>]*>' % self.symbol_report.pk,
            body,
        )
        self.assertIsNotNone(file_panel)
        self.assertIsNotNone(symbol_panel)
        self.assertNotIn(" hidden", file_panel.group(0))
        self.assertIn(" hidden", symbol_panel.group(0))
        self.assertIn(
            'data-impact-report-tab="%s" aria-pressed="true"' % file_report.pk,
            body,
        )

        # Direct and transitive dependents resolve to real snapshot files, not
        # symbol qualified names used as synthetic file paths in the graph.
        self.assertIn("Imports billing/tax.py at billing/api.py:6", body)
        self.assertIn("billing/api.py:6", body)
        self.assertNotIn("?file=billing.invoice.Invoice.total", body)
        self.assertIn("billing/reporting.py", body)
        self.assertIn(">Target <a", body)
        self.assertIn("Affected right away", body)
        self.assertIn("billing/tax.py", body)
        self.assertIn("Why this is medium risk", body)
        self.assertIn("Files to review", body)
        self.assertIn("Tests to check", body)
        self.assertIn("Why we think so", body)
        self.assertIn("What this analysis can’t see", body)
        self.assertIn("Traversal ran to depth 2", body)
        self.assertIn("Max depth 2", body)
        self.assertIn("Not truncated", body)
        self.assertIn("No cycles detected", body)
        # A file target with no immediate line still links to Explorer.
        explorer_url = reverse("digital_twin:explorer", args=[self.project.pk])
        self.assertIn(html.escape(explorer_url + "?file=billing%2Ftax.py"), body)

        # Real report page keeps the citation JSON hook + map and the same
        # derived report view.
        report_page = self.client.get(self._report_url(file_report))
        self.assertEqual(report_page.status_code, 200)
        report_body = report_page.content.decode()
        citation_match = re.search(
            r'id="report-citations"[^>]*data-citations="([^"]*)"',
            report_body,
        )
        self.assertIsNotNone(citation_match)
        self.assertEqual(
            json.loads(html.unescape(citation_match.group(1))),
            file_report.citations,
        )
        self.assertIn('id="citation-map"', report_body)
        self.assertIn("Evidence references", report_body)
        self.assertIn("Imports billing/tax.py at billing/api.py:6", report_body)
        self.assertIn("Open target", report_body)

    def test_post_creates_real_report_and_rejects_invalid_input(self):
        from apps.intelligence.models import ImpactReport

        before = ImpactReport.objects.filter(
            snapshot=self.project.active_snapshot
        ).count()
        response = self.client.post(
            self._url(),
            {
                "target_kind": "file",
                "target_key": "billing/invoice.py",
                "proposed_change": "Change Invoice.total to return Decimal",
                "depth": "2",
            },
        )
        self.assertEqual(response.status_code, 302)
        report = ImpactReport.objects.order_by("-created_at").first()
        self.assertEqual(
            ImpactReport.objects.filter(snapshot=self.project.active_snapshot).count(),
            before + 1,
        )
        self.assertEqual(
            response["Location"],
            reverse(
                "intelligence:impact_report",
                args=[self.project.pk, report.pk],
            ),
        )
        page = self.client.get(response["Location"])
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Change Invoice.total to return Decimal")
        self.assertContains(page, 'id="report-citations"')
        self.assertContains(page, "billing/invoice.py")

        invalid = self.client.post(
            self._url(),
            {
                "target_kind": "file",
                "target_key": "missing/file.py",
                "proposed_change": "Change something meaningful",
                "depth": "2",
            },
            follow=True,
        )
        self.assertContains(invalid, "That file is not part of this snapshot.")
        short = self.client.post(
            self._url(),
            {
                "target_kind": "file",
                "target_key": "billing/invoice.py",
                "proposed_change": "short",
                "depth": "2",
            },
            follow=True,
        )
        self.assertContains(
            short, "Describe the proposed change (at least 10 characters)."
        )
        self.assertEqual(
            ImpactReport.objects.filter(snapshot=self.project.active_snapshot).count(),
            before + 1,
        )

    def test_empty_snapshot_no_snapshot_and_cross_owner_isolation(self):
        from apps.intelligence.models import ImpactReport
        from apps.projects.models import Project

        fresh_owner = make_user("impact-fresh")
        fresh_project, _job = create_project(fresh_owner, name="fresh-service")
        fresh_client = Client()
        fresh_client.force_login(fresh_owner)
        fresh_response = fresh_client.get(
            reverse("intelligence:impact", args=[fresh_project.pk])
        )
        self.assertEqual(fresh_response.status_code, 200)
        self.assertContains(fresh_response, "data-impact-root")
        self.assertContains(fresh_response, 'id="impact-form"')
        self.assertContains(fresh_response, "No impact analyses yet")
        self.assertContains(fresh_response, '<option value="billing/tax.py">')
        self.assertNotContains(fresh_response, "data-impact-sample=")

        draft = Project.objects.create(
            owner=self.owner,
            name="impact-draft",
            source_type=Project.SourceType.ZIP,
            status=Project.Status.DRAFT,
        )
        draft_response = self.client.get(
            reverse("intelligence:impact", args=[draft.pk])
        )
        self.assertEqual(draft_response.status_code, 200)
        self.assertContains(draft_response, "No active snapshot")
        self.assertContains(draft_response, "Open project settings")
        self.assertNotContains(draft_response, "data-impact-root")
        self.assertNotContains(draft_response, 'id="impact-data"')

        intruder = make_user("impact-intruder")
        other = Client()
        other.force_login(intruder)
        self.assertEqual(
            other.get(self._url()).status_code,
            404,
        )
        self.assertEqual(
            other.get(self._report_url()).status_code,
            404,
        )
        self.assertEqual(
            other.get(
                reverse(
                    "intelligence:impact_report",
                    args=[fresh_project.pk, "00000000-0000-0000-0000-000000000000"],
                )
            ).status_code,
            404,
        )
        # A report from another project cannot be opened through this project.
        self.assertEqual(
            self.client.get(
                reverse(
                    "intelligence:impact_report",
                    args=[fresh_project.pk, self.symbol_report.pk],
                )
            ).status_code,
            404,
        )


class LiveChatParityTests(TestCase):
    """Live Ask repository parity: persisted sessions, transcripts, citations
    and the real repository_qa AJAX workflow."""

    @classmethod
    def setUpTestData(cls):
        from apps.intelligence.models import ChatMessage, ChatSession

        cls.owner = make_user("chat-parity")
        cls.project, cls.job = create_project(cls.owner, name="chat-service")
        cls.snapshot = cls.project.active_snapshot

        cls.answer_session = ChatSession.objects.create(
            project=cls.project,
            snapshot=cls.snapshot,
            user=cls.owner,
            title="How is an invoice total calculated?",
        )
        ChatMessage.objects.create(
            session=cls.answer_session,
            role=ChatMessage.Role.USER,
            content="How is an invoice total calculated?",
        )
        ChatMessage.objects.create(
            session=cls.answer_session,
            role=ChatMessage.Role.ASSISTANT,
            content=(
                "**Repository evidence** for the invoice total.\n\n"
                "`billing/invoice.py` returns `apply_tax(self.subtotal)`."
            ),
            citations=[
                {
                    "chunk_id": "chunk-invoice-total",
                    "file_path": "billing/invoice.py",
                    "start_line": 35,
                    "end_line": 39,
                    "symbol": "billing.invoice.Invoice.total",
                }
            ],
            status=ChatMessage.Status.OK,
            meta={"provider": "deterministic", "run_id": "abcdef1234567890"},
        )

        cls.insufficient_session = ChatSession.objects.create(
            project=cls.project,
            snapshot=cls.snapshot,
            user=cls.owner,
            title="Unrelated question",
        )
        ChatMessage.objects.create(
            session=cls.insufficient_session,
            role=ChatMessage.Role.USER,
            content="What is the airspeed velocity of an unladen swallow?",
        )
        ChatMessage.objects.create(
            session=cls.insufficient_session,
            role=ChatMessage.Role.ASSISTANT,
            content=(
                "I could not find evidence in this repository snapshot to "
                "answer that question."
            ),
            citations=[],
            status=ChatMessage.Status.INSUFFICIENT,
            meta={"provider": "deterministic", "run_id": "fedcba9876543210"},
        )

        now = timezone.now()
        ChatSession.objects.filter(pk=cls.answer_session.pk).update(
            updated_at=now - timedelta(minutes=5)
        )
        ChatSession.objects.filter(pk=cls.insufficient_session.pk).update(
            updated_at=now - timedelta(minutes=20)
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.owner)

    def _url(self):
        return reverse("intelligence:chat", args=[self.project.pk])

    def _payload(self, body):
        match = re.search(
            r'<script id="chat-data" type="application/json">(.*?)</script>',
            body,
            re.S,
        )
        self.assertIsNotNone(match)
        return json.loads(match.group(1))

    def test_page_renders_history_transcripts_examples_citations_and_payload(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()

        for needle in (
            'id="chat-data"',
            "data-chat>",
            'data-chat-session="%s"' % self.answer_session.pk,
            'data-chat-session="%s"' % self.insufficient_session.pk,
            'data-chat-transcript="%s">' % self.answer_session.pk,
            'data-chat-transcript="%s" hidden>' % self.insufficient_session.pk,
            "data-chat-current-title",
            "data-chat-current-meta",
            "data-chat-empty",
            "data-chat-form",
            "data-chat-example=",
            "data-chat-history-toggle",
            "data-chat-new",
            'id="chat-history-panel"',
            'id="source-drawer"',
            'id="chat-form"',
            'data-url="%s"' % self._url(),
            'data-session="%s"' % self.answer_session.pk,
            'id="chat-scroll"',
            'id="id_question"',
            'id="chat-send"',
            'id="chat-model"',
            'id="chat-hint"',
            'id="chat-empty-title"',
            'data-cite-source="billing/invoice.py:35-39"',
            'data-cite-claim="billing.invoice.Invoice.total"',
            "billing/invoice.py:35-39",
            "Insufficient evidence",
            "Revision 1",
            "js/chat.js",
            'name="csrfmiddlewaretoken"',
            "<strong data-chat-session-total>2</strong>",
            "<strong>Repository evidence</strong>",
        ):
            with self.subTest(needle=needle):
                self.assertContains(response, needle)

        # Demo fixture identifiers must never leak into the live workspace.
        self.assertNotIn("chat-invoice-total", body)
        self.assertNotIn("chat-billing-imports", body)
        self.assertIn("2 messages · updated", body)
        self.assertIn("Revision 1", body)

        payload = self._payload(body)
        self.assertEqual(payload["defaultSessionId"], str(self.answer_session.pk))
        self.assertEqual(len(payload["sessions"]), 2)
        self.assertEqual(
            payload["sessions"][0]["id"], str(self.answer_session.pk)
        )
        self.assertTrue(payload["examples"])
        self.assertTrue(
            any("billing/" in example["question"] for example in payload["examples"])
        )
        self.assertEqual(payload["scripted"], [])

        first_messages = payload["sessions"][0]["messages"]
        self.assertEqual(first_messages[0]["role"], "user")
        assistant = first_messages[1]
        self.assertEqual(assistant["role"], "assistant")
        self.assertEqual(assistant["status"], "ok")
        self.assertEqual(assistant["statusLabel"], "Answered")
        self.assertEqual(assistant["statusNote"], "")
        # Legacy AJAX fields remain compatible: meta is still the stored dict,
        # alongside the new human-readable metaLabel for the live UI.
        self.assertEqual(assistant["meta"]["provider"], "deterministic")
        self.assertIn("deterministic", assistant["metaLabel"])
        self.assertIn("Repository evidence", assistant["html"])
        citation = assistant["citations"][0]
        self.assertEqual(citation["file"], "billing/invoice.py")
        self.assertEqual(citation["lines"], "35-39")
        self.assertEqual(citation["sourceId"], "billing/invoice.py:35-39")
        self.assertEqual(citation["file_path"], "billing/invoice.py")

        source = payload["sources"]["billing/invoice.py:35-39"]
        self.assertTrue(source["excerpt"])
        self.assertTrue(
            any("apply_tax" in line["text"] for line in source["excerpt"])
        )
        explorer_url = reverse("digital_twin:explorer", args=[self.project.pk])
        self.assertTrue(source["explorerHref"].startswith(explorer_url + "?"))
        self.assertIn("file=billing%2Finvoice.py", source["explorerHref"])
        self.assertIn("line=35", source["explorerHref"])

        older_assistant = payload["sessions"][1]["messages"][1]
        self.assertEqual(older_assistant["status"], "insufficient_evidence")
        self.assertEqual(older_assistant["statusLabel"], "Insufficient evidence")
        self.assertIn("deliberately limited", older_assistant["statusNote"])
        self.assertEqual(older_assistant["citations"], [])

    def test_session_query_selection_and_no_session_states(self):
        response = self.client.get(
            self._url(), {"session": str(self.insufficient_session.pk)}
        )
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn(
            'data-chat-transcript="%s">' % self.insufficient_session.pk,
            body,
        )
        self.assertIn(
            'data-chat-transcript="%s" hidden>' % self.answer_session.pk,
            body,
        )
        self.assertIn(
            'class="pv-chat-session is-active" href="?session=%s" '
            'data-chat-session="%s"'
            % (self.insufficient_session.pk, self.insufficient_session.pk),
            body,
        )
        payload = self._payload(body)
        self.assertEqual(
            payload["defaultSessionId"], str(self.insufficient_session.pk)
        )

        # An invalid session id falls back to the most recent real session.
        fallback = self.client.get(self._url(), {"session": "not-a-session"})
        self.assertEqual(fallback.status_code, 200)
        self.assertEqual(
            self._payload(fallback.content.decode())["defaultSessionId"],
            str(self.answer_session.pk),
        )

        # A snapshot with no conversations renders the live empty state with
        # examples derived from that snapshot.
        fresh_owner = make_user("chat-empty")
        fresh_project, _job = create_project(fresh_owner, name="chat-empty")
        fresh_client = Client()
        fresh_client.force_login(fresh_owner)
        fresh = fresh_client.get(
            reverse("intelligence:chat", args=[fresh_project.pk])
        )
        self.assertEqual(fresh.status_code, 200)
        fresh_body = fresh.content.decode()
        self.assertContains(fresh, "data-chat>")
        self.assertContains(fresh, "data-chat-empty>")
        self.assertContains(fresh, "Ask about this repository")
        self.assertContains(fresh, "data-chat-example=")
        self.assertContains(fresh, "New conversation")
        self.assertContains(fresh, "<strong data-chat-session-total>0</strong>")
        self.assertNotContains(fresh, "data-chat-session=")
        self.assertNotIn('data-session="', fresh_body)
        self.assertIn("No messages yet · Revision 1", fresh_body)

        # A draft project with no snapshot keeps the onboarding state and no
        # chat payload or source drawer.
        draft = Project.objects.create(
            owner=self.owner,
            name="chat-draft",
            source_type=Project.SourceType.ZIP,
            status=Project.Status.DRAFT,
        )
        draft_response = self.client.get(
            reverse("intelligence:chat", args=[draft.pk])
        )
        self.assertEqual(draft_response.status_code, 200)
        self.assertContains(draft_response, "No active snapshot")
        self.assertContains(draft_response, "Open project settings")
        self.assertContains(draft_response, 'id="chat-empty-title"')
        self.assertNotContains(draft_response, "data-chat>")
        self.assertNotContains(draft_response, 'id="chat-data"')
        self.assertNotContains(draft_response, 'id="source-drawer"')

    def test_ajax_post_persists_messages_citations_and_session_update(self):
        from apps.digital_twin.models import SourceFile
        from apps.intelligence.models import ChatMessage, ChatSession

        sessions_before = ChatSession.objects.filter(project=self.project).count()
        messages_before = ChatMessage.objects.filter(
            session__project=self.project
        ).count()
        question = "Where is the invoice total calculated?"
        response = self.client.post(
            self._url(),
            {"question": question},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("session_id", payload)
        self.assertIn("user_message", payload)
        self.assertIn("message", payload)
        self.assertIn("session", payload)
        self.assertIn("sources", payload)

        session = ChatSession.objects.get(pk=payload["session_id"])
        self.assertEqual(session.project, self.project)
        self.assertEqual(session.user, self.owner)
        self.assertEqual(session.snapshot, self.snapshot)
        messages = list(session.messages.order_by("created_at"))
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0].role, ChatMessage.Role.USER)
        self.assertEqual(messages[0].content, question)
        self.assertEqual(payload["user_message"]["content"], question)
        self.assertEqual(payload["session"]["id"], str(session.pk))
        self.assertIn("2 messages", payload["session"]["meta"])
        self.assertEqual(
            ChatSession.objects.filter(project=self.project).count(),
            sessions_before + 1,
        )
        self.assertEqual(
            ChatMessage.objects.filter(session__project=self.project).count(),
            messages_before + 2,
        )

        assistant = payload["message"]
        self.assertEqual(assistant["role"], "assistant")
        self.assertTrue(assistant["content"])
        self.assertEqual(assistant["status"], "ok")
        self.assertEqual(assistant["statusLabel"], "Answered")
        self.assertTrue(assistant["citations"])
        own_paths = set(
            SourceFile.objects.filter(snapshot=self.snapshot).values_list(
                "relative_path", flat=True
            )
        )
        for citation in assistant["citations"]:
            with self.subTest(citation=citation):
                self.assertIn(citation["file_path"], own_paths)
                self.assertIn(citation["sourceId"], payload["sources"])
                source = payload["sources"][citation["sourceId"]]
                self.assertTrue(source["excerpt"])
                self.assertTrue(source["explorerHref"])

        # A follow-up in the same session appends instead of starting a new one.
        follow_up = self.client.post(
            self._url(),
            {
                "question": "How is tax applied to invoices?",
                "session": session.pk,
            },
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(follow_up.status_code, 200)
        follow_payload = follow_up.json()
        self.assertEqual(follow_payload["session_id"], str(session.pk))
        self.assertEqual(
            session.messages.count(),
            4,
        )
        self.assertEqual(
            ChatSession.objects.filter(project=self.project).count(),
            sessions_before + 1,
        )

        # The persisted conversation renders on reload with its real messages.
        page = self.client.get(self._url(), {"session": str(session.pk)})
        self.assertEqual(page.status_code, 200)
        body = page.content.decode()
        self.assertIn(question, body)
        self.assertIn("How is tax applied to invoices?", body)
        self.assertIn('data-cite-source="', body)
        self.assertEqual(
            self._payload(body)["defaultSessionId"], str(session.pk)
        )

        # Tiny questions are rejected without persisting anything.
        before_invalid = ChatMessage.objects.filter(
            session__project=self.project
        ).count()
        invalid = self.client.post(
            self._url(),
            {"question": "ab"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("error", invalid.json())
        self.assertEqual(
            ChatMessage.objects.filter(session__project=self.project).count(),
            before_invalid,
        )

    def test_source_previews_are_snapshot_scoped_and_content_is_escaped(self):
        from apps.intelligence.models import ChatMessage, ChatSession
        from apps.memory.models import MemoryEntry

        entry = MemoryEntry.objects.create(
            project=self.project,
            author=self.owner,
            title="Round invoice totals once with Decimal",
            decision="Quantize once in calculate_total.\nNever store floats.",
            tags="billing",
        )
        session = ChatSession.objects.create(
            project=self.project,
            snapshot=self.snapshot,
            user=self.owner,
            title="<script>alert('title')</script>",
        )
        ChatMessage.objects.create(
            session=session,
            role=ChatMessage.Role.USER,
            content="<script>alert('user')</script>",
        )
        ChatMessage.objects.create(
            session=session,
            role=ChatMessage.Role.ASSISTANT,
            content="<script>alert('assistant')</script>",
            citations=[
                {
                    "file_path": "../secret.txt",
                    "start_line": 1,
                    "end_line": 2,
                    "symbol": "escape",
                },
                {
                    "file_path": "billing/invoice.py",
                    "start_line": 35,
                    "end_line": 39,
                    "symbol": "billing.invoice.Invoice.total",
                },
                {
                    "memory_entry_id": str(entry.pk),
                    "title": entry.title,
                },
            ],
            status=ChatMessage.Status.OK,
            meta={"provider": "deterministic"},
        )

        response = self.client.get(self._url(), {"session": str(session.pk)})
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertNotIn("<script>alert('title')</script>", body)
        self.assertNotIn("<script>alert('user')</script>", body)
        self.assertNotIn("<script>alert('assistant')</script>", body)
        self.assertIn("&lt;script&gt;alert(&#x27;title&#x27;)&lt;/script&gt;", body)
        self.assertIn("&lt;script&gt;alert(&#x27;user&#x27;)&lt;/script&gt;", body)

        payload = self._payload(body)
        target = payload["sessions"][0]
        assistant = next(
            message for message in target["messages"]
            if message["role"] == "assistant"
        )
        self.assertEqual(len(assistant["citations"]), 3)

        unsafe = payload["sources"]["../secret.txt:1-2"]
        self.assertEqual(unsafe["excerpt"], [])
        self.assertEqual(unsafe["explorerHref"], "")

        safe = payload["sources"]["billing/invoice.py:35-39"]
        self.assertTrue(safe["excerpt"])
        self.assertTrue(safe["explorerHref"])

        memory_id = "memory:%s" % entry.pk
        memory_source = payload["sources"][memory_id]
        self.assertEqual(memory_source["kind"], "memory")
        self.assertEqual(memory_source["label"], entry.title)
        self.assertTrue(
            any(
                "Quantize once" in line["text"]
                for line in memory_source["excerpt"]
            )
        )
        self.assertEqual(
            memory_source["detailHref"],
            reverse("memory:detail", args=[self.project.pk, entry.pk]),
        )
        self.assertIn('data-cite-source="%s"' % memory_id, body)

        # Another signed-in user cannot read or post to this project's chat.
        intruder = make_user("chat-intruder")
        other = Client()
        other.force_login(intruder)
        sessions_before = ChatSession.objects.filter(project=self.project).count()
        self.assertEqual(other.get(self._url()).status_code, 404)
        self.assertEqual(
            other.post(
                self._url(),
                {"question": "Where is the invoice total calculated?"},
                headers={"X-Requested-With": "XMLHttpRequest"},
            ).status_code,
            404,
        )
        self.assertEqual(
            ChatSession.objects.filter(project=self.project).count(),
            sessions_before,
        )


class LiveMemoryParityTests(TestCase):
    """Organisational Memory live parity with real persisted entries."""

    @classmethod
    def setUpTestData(cls):
        from apps.memory.models import MemoryEntry

        cls.owner = make_user("memory-parity")
        cls.project, cls.job = create_project(cls.owner)
        cls.snapshot = cls.project.active_snapshot
        cls.search_entry = MemoryEntry.objects.create(
            project=cls.project,
            author=cls.owner,
            title="Use PostgreSQL full-text lookup",
            decision=(
                "Store decisions as structured memory entries and search them "
                "with PostgreSQL full-text indexes."
            ),
            rationale="Keyword search alone missed synonymised decisions.",
            alternatives="Elasticsearch; plain LIKE queries",
            tags="storage, search",
        )
        cls.service_entry = MemoryEntry.objects.create(
            project=cls.project,
            author=cls.owner,
            title="Prefer service layer",
            decision="Keep billing rules in the invoice service.",
            rationale="Keeps HTTP views thin and testable.",
            alternatives="Put rules in the model",
            tags="architecture",
        )
        cls.archived_entry = MemoryEntry.objects.create(
            project=cls.project,
            author=cls.owner,
            title="Adopt dark mode default",
            decision="Default new workspaces to dark mode.",
            rationale="Reduced eye strain during long reviews.",
            tags="ui, search",
            status=MemoryEntry.Status.ARCHIVED,
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.owner)

    def _url(self, project=None):
        return reverse("memory:list", args=[(project or self.project).pk])

    def _payload(self, body):
        match = re.search(
            r'<script id="memory-data" type="application/json">(.*?)</script>',
            body,
            re.S,
        )
        self.assertIsNotNone(match)
        return json.loads(match.group(1))

    def test_list_renders_real_entries_counts_tags_and_payload(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()

        for needle in (
            'id="memory-data"',
            'data-memory-root',
            'data-memory-search',
            'data-memory-status="active"',
            'data-memory-status="archived"',
            'data-memory-status="all"',
            'data-memory-tag="search"',
            'data-memory-count',
            'data-memory-new',
            'id="memory-detail-drawer"',
            'data-memory-detail-page hidden',
            'id="memory-form-dialog"',
            'data-memory-form',
            "How agents use memory",
            "No entries match these filters",
            "Showing 2 of 3 entries",
            "<strong>2</strong> active",
            "<strong>1</strong> archived",
            f"Revision {self.snapshot.revision}",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, body)

        self.assertContains(response, self.search_entry.title)
        self.assertContains(response, self.service_entry.title)
        self.assertNotContains(response, self.archived_entry.title)
        self.assertNotIn("pv-demo-note", body)

        payload = self._payload(body)
        self.assertEqual(payload["state"], "ready")
        self.assertEqual(
            payload["counts"], {"active": 2, "archived": 1, "all": 3}
        )
        self.assertEqual(payload["showing"], 2)
        self.assertEqual(
            payload["revisionLabel"], f"Revision {self.snapshot.revision}"
        )
        self.assertEqual(payload["status"], "active")
        self.assertEqual(payload["query"], "")
        self.assertEqual(payload["activeTag"], "")
        self.assertEqual(
            payload["createUrl"],
            reverse("memory:create", args=[self.project.pk]),
        )

        entries = {item["id"]: item for item in payload["entries"]}
        self.assertEqual(
            set(entries), {str(self.search_entry.pk), str(self.service_entry.pk)}
        )
        search_item = entries[str(self.search_entry.pk)]
        self.assertEqual(search_item["title"], self.search_entry.title)
        self.assertEqual(search_item["tags"], ["storage", "search"])
        self.assertEqual(search_item["statusLabel"], "Active")
        self.assertEqual(search_item["toggleLabel"], "Archive")
        self.assertEqual(search_item["author"], self.owner.username)
        self.assertIn("postgresql", search_item["search"])
        self.assertIn("eligible for retrieval", search_item["retrievalNote"].lower())
        self.assertEqual(
            search_item["detailUrl"],
            reverse(
                "memory:detail",
                args=[self.project.pk, self.search_entry.pk],
            ),
        )
        self.assertEqual(
            search_item["editUrl"],
            reverse("memory:edit", args=[self.project.pk, self.search_entry.pk]),
        )
        self.assertEqual(
            search_item["archiveUrl"],
            reverse(
                "memory:archive",
                args=[self.project.pk, self.search_entry.pk],
            ),
        )

        tags = {tag["name"].lower(): tag["count"] for tag in payload["tags"]}
        self.assertEqual(tags["search"], 2)
        self.assertEqual(tags["architecture"], 1)
        self.assertEqual(tags["ui"], 1)

    def test_filters_come_from_real_rows_and_keep_whole_project_counts(self):
        invoice = self.client.get(self._url(), {"q": "invoice"})
        self.assertEqual(invoice.status_code, 200)
        invoice_body = invoice.content.decode()
        self.assertIn(self.service_entry.title, invoice_body)
        self.assertNotIn(self.search_entry.title, invoice_body)
        self.assertNotIn(self.archived_entry.title, invoice_body)
        invoice_payload = self._payload(invoice_body)
        self.assertEqual(invoice_payload["query"], "invoice")
        self.assertEqual(invoice_payload["showing"], 1)
        self.assertEqual(
            [item["id"] for item in invoice_payload["entries"]],
            [str(self.service_entry.pk)],
        )
        self.assertEqual(
            invoice_payload["counts"], {"active": 2, "archived": 1, "all": 3}
        )

        archived = self.client.get(self._url(), {"status": "archived"})
        archived_body = archived.content.decode()
        self.assertIn(self.archived_entry.title, archived_body)
        self.assertNotIn(self.search_entry.title, archived_body)
        self.assertNotIn(self.service_entry.title, archived_body)
        archived_payload = self._payload(archived_body)
        self.assertEqual(archived_payload["status"], "archived")
        self.assertEqual(archived_payload["showing"], 1)
        self.assertEqual(archived_payload["entries"][0]["statusLabel"], "Archived")
        self.assertEqual(archived_payload["entries"][0]["toggleLabel"], "Restore")

        by_tag = self.client.get(
            self._url(), {"tag": "search", "status": "all"}
        )
        by_tag_body = by_tag.content.decode()
        self.assertIn(self.search_entry.title, by_tag_body)
        self.assertIn(self.archived_entry.title, by_tag_body)
        self.assertNotIn(self.service_entry.title, by_tag_body)
        by_tag_payload = self._payload(by_tag_body)
        self.assertEqual(by_tag_payload["activeTag"], "search")
        self.assertEqual(by_tag_payload["status"], "all")
        self.assertEqual(by_tag_payload["showing"], 2)
        active_tag = next(
            tag for tag in by_tag_payload["tags"] if tag["name"].lower() == "search"
        )
        self.assertEqual(active_tag["count"], 2)

        # Invalid persisted filter falls back to active entries.
        fallback = self.client.get(self._url(), {"status": "unknown"})
        fallback_payload = self._payload(fallback.content.decode())
        self.assertEqual(fallback_payload["status"], "active")
        self.assertEqual(fallback_payload["showing"], 2)

        # The JSON endpoint mirrors the filtered view model.
        api = self.client.get(self._url(), {"format": "json", "q": "invoice"})
        self.assertEqual(api.status_code, 200)
        self.assertEqual(api["Content-Type"].split(";")[0], "application/json")
        api_payload = api.json()
        self.assertEqual(api_payload["counts"]["all"], 3)
        self.assertEqual(api_payload["query"], "invoice")
        self.assertEqual(
            [item["id"] for item in api_payload["entries"]],
            [str(self.service_entry.pk)],
        )

    def test_ajax_create_edit_archive_require_csrf_and_preserve_validation(self):
        from apps.memory.models import MemoryEntry

        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        page = strict.get(self._url())
        self.assertEqual(page.status_code, 200)
        token = strict.cookies["csrftoken"].value
        create_url = reverse("memory:create", args=[self.project.pk])
        payload = {
            "title": "Cache invoice totals",
            "decision": "Cache totals per invoice revision in Redis.",
            "rationale": "Repeated PDF rendering recomputed totals.",
            "alternatives": "Materialised view",
            "tags": "performance, cache, performance",
        }

        # Missing CSRF token is still rejected.
        blocked = strict.post(
            create_url,
            payload,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(blocked.status_code, 403)
        self.assertFalse(
            MemoryEntry.objects.filter(
                project=self.project, title="Cache invoice totals"
            ).exists()
        )

        created = strict.post(
            create_url,
            payload,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(created.status_code, 200)
        created_json = created.json()
        self.assertTrue(created_json["ok"])
        self.assertEqual(
            created_json["detail_url"],
            reverse(
                "memory:detail", args=[self.project.pk, created_json["entry"]["id"]]
            ),
        )
        self.assertEqual(created_json["entry"]["title"], "Cache invoice totals")
        self.assertEqual(created_json["entry"]["tags"], ["performance", "cache"])
        entry = MemoryEntry.objects.get(pk=created_json["entry"]["id"])
        self.assertEqual(entry.project, self.project)
        self.assertEqual(entry.author, self.owner)

        invalid = strict.post(
            create_url,
            {"title": "x", "decision": "y", "tags": ""},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(invalid.status_code, 400)
        invalid_json = invalid.json()
        self.assertFalse(invalid_json["ok"])
        self.assertIn("at least 3 characters", invalid_json["error"])
        self.assertTrue(invalid_json["errors"]["title"])
        self.assertEqual(
            MemoryEntry.objects.filter(project=self.project).count(), 4
        )

        edit_url = reverse(
            "memory:edit", args=[self.project.pk, self.service_entry.pk]
        )
        updated = strict.post(
            edit_url,
            {
                "title": "Keep service layer",
                "decision": "Keep billing rules in a dedicated service object.",
                "rationale": "Views stay thin.",
                "alternatives": "Fat models",
                "tags": "architecture",
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(updated.status_code, 200)
        updated_json = updated.json()
        self.assertTrue(updated_json["ok"])
        self.assertEqual(updated_json["entry"]["title"], "Keep service layer")
        self.service_entry.refresh_from_db()
        self.assertEqual(self.service_entry.title, "Keep service layer")
        self.assertEqual(self.service_entry.decision, "Keep billing rules in a dedicated service object.")

        bad_edit = strict.post(
            edit_url,
            {"title": "no", "decision": "bad", "tags": ""},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(bad_edit.status_code, 400)
        self.assertFalse(bad_edit.json()["ok"])
        self.service_entry.refresh_from_db()
        self.assertEqual(self.service_entry.title, "Keep service layer")

        archive_url = reverse(
            "memory:archive", args=[self.project.pk, self.service_entry.pk]
        )
        archived = strict.post(
            archive_url,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(archived.status_code, 200)
        archived_json = archived.json()
        self.assertTrue(archived_json["ok"])
        self.assertEqual(archived_json["entry"]["status"], "archived")
        self.assertEqual(archived_json["entry"]["toggleLabel"], "Restore")
        self.assertIn("archived", archived_json["message"].lower())
        self.service_entry.refresh_from_db()
        self.assertEqual(self.service_entry.status, MemoryEntry.Status.ARCHIVED)

        restored = strict.post(
            archive_url,
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(restored.status_code, 200)
        restored_json = restored.json()
        self.assertEqual(restored_json["entry"]["status"], "active")
        self.assertEqual(restored_json["entry"]["toggleLabel"], "Archive")
        self.assertIn("restored", restored_json["message"].lower())
        self.service_entry.refresh_from_db()
        self.assertEqual(self.service_entry.status, MemoryEntry.Status.ACTIVE)

    def test_draft_project_onboarding_has_no_payload_and_records_real_entries(self):
        from apps.memory.models import MemoryEntry

        draft = Project.objects.create(
            owner=self.owner,
            name="draft-memory",
            source_type=Project.SourceType.ZIP,
            status=Project.Status.DRAFT,
        )
        response = self.client.get(self._url(draft))
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        for needle in (
            "No decisions recorded yet",
            "What Memory will hold",
            "No snapshot yet",
            "Record a decision",
            'id="memory-form-dialog"',
            'data-memory-new',
            f'action="{reverse("memory:create", args=[draft.pk])}"',
            "How agents use memory",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, body)
        self.assertNotIn('id="memory-data"', body)
        self.assertNotIn("data-memory-root", body)
        self.assertNotIn('id="memory-detail-drawer"', body)
        self.assertNotIn("data-memory-search", body)

        # A decision can be recorded before a snapshot exists, and then the
        # list renders it with a truthful no-snapshot notice.
        entry = MemoryEntry.objects.create(
            project=draft,
            author=self.owner,
            title="Start with a monolith",
            decision="Keep one deployable service until scale requires split.",
            tags="architecture",
        )
        after = self.client.get(self._url(draft))
        after_body = after.content.decode()
        self.assertIn(entry.title, after_body)
        self.assertIn("No active snapshot yet", after_body)
        self.assertIn("Decisions are saved with this project", after_body)
        self.assertIn('id="memory-data"', after_body)
        payload = self._payload(after_body)
        self.assertEqual(payload["state"], "ready")
        self.assertEqual(payload["revisionLabel"], "No active snapshot")
        self.assertEqual(payload["counts"], {"active": 1, "archived": 0, "all": 1})
        self.assertEqual([item["id"] for item in payload["entries"]], [str(entry.pk)])

        api = self.client.get(self._url(draft), {"format": "json"})
        self.assertEqual(api.status_code, 200)
        self.assertEqual(api.json()["counts"]["all"], 1)

    def test_snapshot_without_entries_shows_filterable_empty_state(self):
        fresh_owner = make_user("memory-empty")
        fresh_project, _job = create_project(fresh_owner, name="memory-empty")
        client = Client()
        client.force_login(fresh_owner)
        response = client.get(self._url(fresh_project))
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        for needle in (
            'id="memory-data"',
            'data-memory-root',
            'data-memory-empty-total',
            "No decisions recorded yet",
            "Record the first decision",
            "No tags yet.",
            "Showing 0 of 0 entries",
            "data-memory-search",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, body)
        payload = self._payload(body)
        self.assertEqual(payload["state"], "ready")
        self.assertEqual(payload["entries"], [])
        self.assertEqual(payload["counts"], {"active": 0, "archived": 0, "all": 0})
        self.assertEqual(payload["tags"], [])

    def test_escaping_and_long_decision_summary(self):
        from apps.memory.models import MemoryEntry

        evil_title = "<script>alert('memory')</script>"
        evil_decision = (
            "<img src=x onerror=alert(1)> "
            + ("Long decision text " * 20)
        )
        entry = MemoryEntry.objects.create(
            project=self.project,
            author=self.owner,
            title=evil_title,
            decision=evil_decision,
            tags="<b>tag</b>",
        )
        response = self.client.get(self._url(self.project))
        body = response.content.decode()
        self.assertNotIn(evil_title, body)
        self.assertIn("&lt;script&gt;alert(&#x27;memory&#x27;)&lt;/script&gt;", body)
        self.assertNotIn("<img src=x onerror=alert(1)>", body)
        payload = self._payload(body)
        item = next(
            entry_item
            for entry_item in payload["entries"]
            if entry_item["id"] == str(entry.pk)
        )
        self.assertEqual(item["title"], evil_title)
        self.assertEqual(item["decision"], evil_decision.strip())
        self.assertTrue(item["decisionSummary"].endswith("..."))
        self.assertLessEqual(len(item["decisionSummary"]), 173)

        api = self.client.get(self._url(self.project), {"format": "json"})
        self.assertEqual(api.status_code, 200)
        api_item = next(
            entry_item
            for entry_item in api.json()["entries"]
            if entry_item["id"] == str(entry.pk)
        )
        self.assertEqual(api_item["title"], evil_title)

    def test_cross_owner_memory_routes_and_json_remain_404(self):
        from apps.memory.models import MemoryEntry

        intruder = make_user("memory-intruder")
        intruder_client = Client()
        intruder_client.force_login(intruder)
        self.assertEqual(intruder_client.get(self._url()).status_code, 404)
        self.assertEqual(
            intruder_client.get(self._url(), {"format": "json"}).status_code,
            404,
        )
        create_url = reverse("memory:create", args=[self.project.pk])
        edit_url = reverse(
            "memory:edit", args=[self.project.pk, self.service_entry.pk]
        )
        archive_url = reverse(
            "memory:archive", args=[self.project.pk, self.service_entry.pk]
        )
        for url, method in (
            (create_url, intruder_client.post),
            (edit_url, intruder_client.post),
            (archive_url, intruder_client.post),
        ):
            with self.subTest(url=url):
                self.assertEqual(
                    method(
                        url,
                        {"title": "Hijack", "decision": "Nope nope"},
                        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
                    ).status_code,
                    404,
                )
        self.assertEqual(
            intruder_client.get(
                reverse(
                    "memory:detail",
                    args=[self.project.pk, self.service_entry.pk],
                )
            ).status_code,
            404,
        )
        self.assertFalse(
            MemoryEntry.objects.filter(
                project=self.project, title="Hijack"
            ).exists()
        )
