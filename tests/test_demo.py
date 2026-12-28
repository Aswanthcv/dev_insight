"""UI preview at /demo/: sample-data pages, no login, no writes, no live links."""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.demo.sample_data import (
    ICON_NAMES,
    SAMPLE_PROJECTS,
    SCREENS,
    SECTION_ORDER,
)


@override_settings(DEMO_UI_ENABLED=True)
class DemoPreviewTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_preview_hub_renders_without_login_and_no_database_queries(self):
        with self.assertNumQueries(0):
            response = self.client.get(reverse("demo:projects"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your projects")
        self.assertContains(response, "Add project")
        self.assertContains(response, "Module screens")
        for project in SAMPLE_PROJECTS:
            self.assertContains(response, project["name"])
        for section in SECTION_ORDER:
            self.assertContains(
                response,
                reverse(
                    "demo:screen",
                    kwargs={"sample_id": "billing-service", "section": section},
                ),
            )

    @override_settings(DEMO_UI_ENABLED=True)
    def test_every_module_renders_for_every_sample_project_with_no_queries(self):
        for project in SAMPLE_PROJECTS:
            for section in SECTION_ORDER:
                url = reverse(
                    "demo:screen",
                    kwargs={"sample_id": project["id"], "section": section},
                )
                with self.subTest(project=project["id"], section=section):
                    with self.assertNumQueries(0):
                        response = self.client.get(url)
                    self.assertEqual(response.status_code, 200)
                    self.assertContains(response, SCREENS[section]["title"])
                    self.assertContains(response, "Workspace owner")
                    self.assertNotContains(response, "Preview mode")
                    self.assertNotContains(response, "Sample data")
                    self.assertNotContains(response, "Preview only")
                    self.assertNotContains(response, "Curated sample")
                    self.assertContains(response, f'href="{url}"')
                    self.assertContains(response, 'aria-current="page"')
                    self.assertContains(response, 'data-menu-trigger')
                    self.assertContains(response, 'id="sidebar-toggle"')
                    self.assertNotContains(response, "This is a shell preview")
                    self.assertNotContains(response, "Planned for Phase")
                    self.assertNotContains(response, 'class="pv-pager')
                    self.assertNotContains(response, 'aria-label="Module pages"')

    def test_hub_marks_all_nine_screens_as_ready(self):
        response = self.client.get(reverse("demo:projects"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "9 modules")
        self.assertNotContains(response, "shell previews")
        self.assertNotContains(response, "Phase 2")
        self.assertNotContains(response, "Phase 3")
        self.assertNotContains(response, "Phase 4")
        self.assertNotContains(response, "· shell")
        self.assertNotContains(response, "UI kit")

    def test_add_project_walkthrough_renders_accepted_sources_without_queries(self):
        add_url = reverse("demo:add-project")
        with self.assertNumQueries(0):
            response = self.client.get(add_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "New project")
        self.assertContains(response, "After analysis")
        self.assertContains(response, "Add project")
        self.assertContains(response, "Fill example details")
        self.assertContains(response, "data-add-project-form")
        self.assertNotContains(response, "Preview mode")
        self.assertNotContains(response, "Sample data")
        self.assertNotContains(response, "Preview-only walkthrough")
        self.assertNotContains(response, "Sample walkthrough")
        self.assertNotContains(response, "Preview only")
        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, f'href="{add_url}"')
        self.assertNotContains(response, 'method="post"')
        for label in ("ZIP archive", "Folder upload", "GitHub repository"):
            self.assertContains(response, label)
        self.assertContains(response, "Only .zip archives are accepted.")
        self.assertContains(response, "https://github.com/owner/repo")
        self.assertContains(response, "Path traversal, symlinks and secret files are rejected.")
        self.assertContains(response, "5,000")
        self.assertContains(
            response,
            reverse(
                "demo:screen",
                kwargs={"sample_id": "billing-service", "section": "overview"},
            ),
        )

    def test_add_project_is_linked_from_hub_and_demo_workspace_navigation(self):
        add_url = reverse("demo:add-project")
        hub = self.client.get(reverse("demo:projects"))
        self.assertEqual(hub.status_code, 200)
        self.assertContains(hub, f'href="{add_url}"')
        self.assertContains(hub, "Add project")
        for label in ("ZIP archive", "Folder upload", "GitHub repository"):
            self.assertContains(hub, label)

        workspace = self.client.get(
            reverse(
                "demo:screen",
                kwargs={"sample_id": "billing-service", "section": "overview"},
            )
        )
        self.assertEqual(workspace.status_code, 200)
        self.assertContains(workspace, f'href="{add_url}"')
        self.assertContains(workspace, "Add project")

    def test_overview_ready_state_shows_metrics_provenance_and_limitations(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "billing-service", "section": "overview"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revision 3 is ready")
        self.assertContains(response, "Snapshot metrics")
        self.assertContains(response, "Language composition")
        self.assertContains(response, "Recent commits")
        self.assertContains(response, "Snapshot provenance")
        self.assertContains(response, "Limitations")
        self.assertContains(response, "Explore this snapshot")
        for metric in ("Files", "Symbols", "Graph edges", "Dependencies", "Commits", "Weak components"):
            self.assertContains(response, f'<p class="pv-metric__label">{metric}</p>', html=True)
        self.assertContains(response, "a3f9c21e")
        self.assertContains(response, "Dynamic imports in web/app.js")
        self.assertContains(response, 'data-dialog-open="reindex-dialog"')
        self.assertContains(response, 'id="reindex-dialog"')
        self.assertNotContains(response, 'id="connect-dialog"')
        self.assertContains(
            response,
            reverse("demo:screen", kwargs={"sample_id": "billing-service", "section": "explorer"}),
        )

    def test_overview_processing_state_keeps_previous_snapshot_visible(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "mobile-gateway", "section": "overview"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revision 2 is being built")
        self.assertContains(response, "Showing numbers from Revision 1")
        self.assertContains(response, "Revision 1 metrics")
        self.assertContains(response, 'aria-valuenow="64"')
        self.assertContains(response, "Resolving references")
        self.assertContains(response, "No git history captured")
        self.assertContains(response, "Build details")
        self.assertNotContains(response, 'id="reindex-dialog"')
        self.assertNotContains(response, 'id="connect-dialog"')

    def test_overview_draft_state_shows_onboarding_without_fake_metrics(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "design-notes", "section": "overview"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Build the first snapshot")
        self.assertContains(response, "What happens next")
        self.assertContains(response, "1. Add a source")
        self.assertContains(response, "3. Open the workspace")
        self.assertContains(response, 'data-dialog-open="connect-dialog"')
        self.assertContains(response, 'id="connect-dialog"')
        self.assertNotContains(response, "Snapshot metrics")
        self.assertNotContains(response, 'id="reindex-dialog"')

    def test_settings_ready_state_shows_general_details_timeline_and_history(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "billing-service", "section": "settings"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "General details")
        self.assertContains(response, 'data-demo-form')
        self.assertContains(response, 'value="Billing Service"')
        self.assertContains(response, "Snapshots")
        self.assertContains(response, 'class="pv-snapshot is-active" aria-current="true"')
        self.assertContains(response, "Revision 3")
        self.assertContains(response, "Superseded")
        self.assertContains(response, "Ingestion history")
        self.assertContains(response, "Activating snapshot")
        self.assertContains(response, "re-index")
        self.assertContains(response, "Danger zone")
        self.assertContains(response, 'data-dialog-open="reindex-dialog"')
        self.assertContains(response, 'id="reindex-dialog"')
        self.assertContains(response, 'id="delete-dialog"')
        self.assertContains(response, 'data-confirm-value="Billing Service"')
        self.assertContains(response, "data-confirm-action")
        self.assertNotContains(response, 'id="retry-dialog"')
        self.assertNotContains(response, "Re-index unavailable")

    def test_settings_processing_state_surfaces_progress_failure_and_retry(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "mobile-gateway", "section": "settings"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Re-index unavailable")
        self.assertContains(response, "A build is already running")
        self.assertContains(response, 'disabled aria-describedby="reindex-hint"')
        self.assertContains(response, "Revision 1 stays live until this build finishes.")
        self.assertContains(response, 'aria-valuenow="64"')
        self.assertContains(response, "Embedding provider timed out after 3 attempts.")
        self.assertContains(response, "Retry stage")
        self.assertContains(response, 'data-dialog-open="retry-dialog"')
        self.assertContains(response, 'id="retry-dialog"')
        self.assertContains(response, "Previous attempt failed after 3 attempts")
        self.assertContains(response, 'data-confirm-value="Mobile Gateway"')
        self.assertNotContains(response, 'id="reindex-dialog"')

    def test_settings_draft_state_shows_empty_history_and_disabled_reindex(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "design-notes", "section": "settings"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Re-index unavailable")
        self.assertContains(response, "Connect a source before re-indexing")
        self.assertContains(response, "No snapshots yet")
        self.assertContains(response, "No ingestion runs yet")
        self.assertContains(response, "Not connected")
        self.assertContains(response, 'id="delete-dialog"')
        self.assertContains(response, 'data-confirm-value="Design Notes"')
        self.assertNotContains(response, 'id="reindex-dialog"')
        self.assertNotContains(response, 'id="retry-dialog"')

    def test_explorer_ready_state_renders_source_symbols_and_explain_drawer(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "billing-service", "section": "explorer"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "billing/invoice.py")
        self.assertContains(response, 'id="explorer-data"')
        self.assertContains(response, 'data-explorer')
        self.assertContains(response, "Invoice line assembly and total calculation.")
        self.assertContains(response, 'data-line="1"')
        self.assertContains(response, "class Invoice")
        self.assertContains(response, "Explain this file")
        self.assertContains(response, 'id="explain-drawer"')
        self.assertContains(response, "Open digital twin")
        self.assertContains(response, 'data-explorer-pane="files"')
        self.assertContains(response, "Filter files or symbols")
        self.assertContains(response, 'aria-label="Filter files by name or symbol"')
        self.assertNotContains(response, "Curated sample.")

    def test_explorer_processing_state_is_labelled_as_a_revision_one_subset(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "mobile-gateway", "section": "explorer"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revision 1 is live while Revision 2 builds")
        self.assertContains(response, "Showing 8 of 44 files and 14 of 190 symbols from Revision 1.")
        self.assertNotContains(response, "Curated sample")
        self.assertContains(response, "gateway/api/SessionController.kt")
        self.assertContains(response, 'id="explorer-data"')
        self.assertContains(response, "Build details")

    def test_explorer_draft_state_shows_onboarding_without_code_or_payload(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "design-notes", "section": "explorer"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No files to explore yet")
        self.assertContains(response, 'data-dialog-open="connect-dialog"')
        self.assertContains(response, 'id="connect-dialog"')
        self.assertNotContains(response, 'id="explorer-data"')
        self.assertNotContains(response, 'data-explorer')

    def test_twin_ready_state_renders_entity_tabs_rows_and_inspector(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "billing-service", "section": "twin"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="twin-data"')
        self.assertContains(response, 'data-twin')
        for key in ("files", "symbols", "edges", "dependencies", "commits"):
            self.assertContains(response, f'id="twin-tab-{key}"')
            self.assertContains(response, f'data-twin-panel="{key}"')
        self.assertContains(response, 'data-twin-row="files:0"')
        self.assertContains(response, 'data-twin-row="edges:0"')
        self.assertContains(response, 'data-twin-row="dependencies:0"')
        self.assertContains(response, 'data-twin-row="commits:0"')
        self.assertContains(response, "a3f9c21e")
        self.assertContains(response, "legacy-billing-sdk")
        self.assertContains(response, "stripe_webhook.py")
        self.assertContains(response, "Showing 12 of 12")
        self.assertContains(response, "Showing 64 of 64")
        self.assertContains(response, 'id="twin-inspector"')
        self.assertNotContains(response, "No git history captured")

    def test_twin_processing_state_keeps_revision_one_subset_and_empty_commit_state(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "mobile-gateway", "section": "twin"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revision 1 is live while Revision 2 builds")
        self.assertContains(
            response,
            "Revision 1 snapshot: 8 of 44 files, 14 of 190 symbols, 14 of 270 relationships and 6 of 12 dependencies.",
        )
        self.assertNotContains(response, "Curated sample")
        self.assertContains(response, "Showing 8 of 44 files from Revision 1. Revision 2 is building (64%).")
        self.assertContains(response, "Showing 14 of 270 relationships from Revision 1. Revision 2 is building (64%).")
        self.assertContains(response, "No git history captured")
        self.assertContains(response, "This project was uploaded as a folder, so commits are not available.")
        self.assertContains(response, "gateway/api/SessionController.kt")
        self.assertContains(response, 'data-twin-row="dependencies:5"')
        self.assertNotContains(response, 'data-twin-row="commits:')

    def test_twin_draft_state_shows_onboarding_without_entity_payload(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "design-notes", "section": "twin"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No repository model to inspect yet")
        self.assertContains(response, 'data-dialog-open="connect-dialog"')
        self.assertContains(response, 'id="connect-dialog"')
        self.assertNotContains(response, 'id="twin-data"')
        self.assertNotContains(response, "No git history captured")

    def test_architecture_ready_state_renders_graph_data_legend_and_table(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "billing-service", "section": "architecture"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="architecture-data"')
        self.assertContains(response, 'viewBox="0 0 1160 920"')
        self.assertContains(response, 'data-arch-node="sym-calculate-total"')
        self.assertContains(response, 'data-arch-node="unresolved-legacy-tax"')
        self.assertContains(response, 'data-arch-node="route-invoice-create"')
        self.assertContains(response, "How to read this map")
        self.assertContains(response, "Relationship table")
        self.assertContains(response, 'data-arch-edge-row="63"')
        self.assertContains(response, "Show all 64 relationships")
        self.assertContains(response, "Small-screen reading mode")
        self.assertContains(response, 'data-arch-edge-toggle="CONTAINS"')
        self.assertContains(response, "Verified")
        self.assertContains(response, "Inferred")
        self.assertContains(response, "Unresolved")
        self.assertContains(response, 'id="arch-inspector"')
        self.assertNotContains(response, "Curated sample.")

    def test_architecture_processing_state_is_labelled_as_a_revision_one_subset(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "mobile-gateway", "section": "architecture"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revision 1 is live while Revision 2 builds")
        self.assertContains(
            response,
            "Revision 1 snapshot: 12 of 134 nodes and 14 of 270 relationships.",
        )
        self.assertNotContains(response, "Curated sample")
        self.assertContains(response, 'data-arch-node="m-ext-ktor"')
        self.assertContains(response, 'data-arch-edge-row="13"')
        self.assertContains(response, "Show all 14 relationships")
        self.assertContains(response, "12 of 134")
        self.assertContains(response, "14 of 270")

    def test_architecture_draft_state_shows_onboarding_without_graph_payload(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "design-notes", "section": "architecture"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No system map yet")
        self.assertContains(response, 'data-dialog-open="connect-dialog"')
        self.assertContains(response, 'id="connect-dialog"')
        self.assertNotContains(response, 'id="architecture-data"')
        self.assertNotContains(response, "Relationship table")

    def test_documentation_ready_state_renders_library_document_citations_and_source_drawer(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "billing-service", "section": "documentation"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="documentation-data"')
        self.assertContains(response, "data-doc-root")
        self.assertContains(response, 'data-doc-select="doc-billing-overview"')
        self.assertContains(response, 'data-doc-select="doc-billing-calculate-total"')
        self.assertContains(response, 'data-doc-group="symbol"')
        self.assertContains(response, "<strong>4</strong> generated documents")
        self.assertContains(response, "<strong>31</strong> validated citations")
        self.assertContains(
            response,
            'data-doc-panel="doc-billing-overview" data-doc-title="Billing Service overview">',
        )
        self.assertContains(
            response,
            'data-doc-panel="doc-billing-tax-file" data-doc-title="billing/tax.py" hidden>',
        )
        self.assertContains(response, 'data-cite-source="billing/invoice.py:35-41"')
        self.assertContains(response, "data-cite-claim=")
        self.assertContains(response, "Applies an optional discount")
        self.assertContains(response, 'id="source-drawer"')
        self.assertContains(response, 'id="doc-generate-dialog"')
        self.assertContains(response, "data-doc-scope-input")
        self.assertContains(response, 'value="billing/invoice.py::calculate_total"')
        self.assertContains(response, 'data-doc-download="Billing Service overview"')
        self.assertNotContains(response, 'data-dialog-open="connect-dialog"')
        payload = response.context["documentation"]["payload"]
        source = payload["sources"]["billing/invoice.py:35-41"]
        self.assertEqual(source["file"], "billing/invoice.py")
        self.assertEqual(source["lines"], "35-41")
        self.assertEqual(
            source["excerpt"][0],
            {"num": 35, "text": 'def calculate_total(items, region="GB", discount=0):'},
        )
        self.assertEqual(
            [line["num"] for line in source["excerpt"]],
            [35, 36, 37, 38, 39, 40, 41],
        )
        self.assertTrue(source["explorerHref"].endswith("explorer/?file=billing%2Finvoice.py&lines=35-41"))

    def test_documentation_processing_state_is_labelled_as_a_revision_one_subset(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "mobile-gateway", "section": "documentation"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revision 1 is live while Revision 2 builds")
        self.assertContains(
            response,
            "Revision 1 snapshot: 3 generated documents over 8 of 44 files. Revision 2 is building (64%).",
        )
        self.assertNotContains(response, "Curated sample")
        self.assertContains(response, 'data-doc-select="doc-mobile-create-session"')
        self.assertContains(response, 'data-doc-group="file"')
        self.assertContains(response, 'id="documentation-data"')
        self.assertNotContains(response, 'data-doc-select="doc-billing-overview"')
        self.assertNotContains(response, 'data-dialog-open="connect-dialog"')

    def test_documentation_draft_state_shows_onboarding_without_payload_or_drawer(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "design-notes", "section": "documentation"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No documentation yet")
        self.assertContains(response, 'data-dialog-open="connect-dialog"')
        self.assertContains(response, 'id="connect-dialog"')
        self.assertNotContains(response, 'id="documentation-data"')
        self.assertNotContains(response, "data-doc-root")
        self.assertNotContains(response, 'id="source-drawer"')
        self.assertNotContains(response, 'id="doc-generate-dialog"')

    def test_impact_ready_state_renders_form_samples_and_reports(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "billing-service", "section": "impact"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="impact-data"')
        self.assertContains(response, "data-impact-root")
        self.assertContains(response, "data-impact-form")
        self.assertContains(response, "Try a change")
        self.assertNotContains(response, 'class="pv-pager')
        self.assertContains(response, 'data-impact-sample="impact-tax-file"')
        self.assertContains(response, 'data-impact-report-tab="impact-calculate-total"')
        self.assertContains(response, 'data-impact-report-tab="impact-tax-file"')
        self.assertContains(response, "<strong>2</strong> reports")
        self.assertNotContains(response, "sample report")
        self.assertContains(
            response,
            'data-impact-report-panel="impact-calculate-total" aria-labelledby="report-title-impact-calculate-total">',
        )
        self.assertContains(
            response,
            'data-impact-report-panel="impact-tax-file" aria-labelledby="report-title-impact-tax-file" hidden>',
        )
        self.assertContains(response, "High risk")
        self.assertContains(response, "Max depth 3")
        self.assertContains(response, "Not truncated")
        self.assertContains(response, "Direct dependents")
        self.assertContains(response, "Transitive dependents")
        self.assertContains(response, "Evidence paths")
        self.assertContains(response, "Files to review")
        self.assertContains(response, "Suggested tests")
        self.assertContains(response, "billing/invoice.py:35-41")
        self.assertContains(response, "billing/reporting.py:29-48")
        self.assertContains(response, "Invoice.total()")
        self.assertContains(response, "build_monthly_report()")
        self.assertContains(response, "CALLS")
        self.assertContains(response, "Rounding boundary")
        self.assertContains(response, "No test files exist in Revision 3.")
        self.assertContains(response, '<option value="billing/tax.py"></option>')
        self.assertContains(response, 'list="impact-symbol-options"')
        self.assertContains(response, 'id="impact-file-options"')
        self.assertContains(response, 'id="impact-symbol-options"')
        self.assertNotContains(response, 'data-dialog-open="connect-dialog"')
        payload = response.context["impact"]["payload"]
        self.assertEqual([report["id"] for report in payload["reports"]], ["impact-calculate-total", "impact-tax-file"])
        self.assertEqual(payload["reports"][0]["target"]["kind"], payload["defaultKind"])
        self.assertTrue(payload["reports"][0]["direct"])
        self.assertTrue(payload["reports"][0]["transitive"])
        self.assertTrue(payload["reports"][0]["evidence"])
        self.assertTrue(payload["reports"][0]["impacted_files"])
        self.assertTrue(payload["reports"][0]["suggested_tests"])

    def test_impact_processing_state_is_labelled_as_a_revision_one_subset(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "mobile-gateway", "section": "impact"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revision 1 is live while Revision 2 builds")
        self.assertContains(
            response,
            "Revision 1 snapshot: 1 report over 8 of 44 files. Revision 2 is building (64%).",
        )
        self.assertContains(response, "<strong>1</strong> report")
        self.assertNotContains(response, "Curated sample")
        self.assertNotContains(response, "sample report")
        self.assertContains(response, 'data-impact-report-panel="impact-session-controller"')
        self.assertContains(response, "gateway/api/SessionController.kt")
        self.assertNotContains(response, "impact-calculate-total")
        self.assertNotContains(response, "impact-tax-file")
        self.assertNotContains(response, 'data-dialog-open="connect-dialog"')

    def test_impact_draft_state_shows_onboarding_without_form_or_reports(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "design-notes", "section": "impact"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No change impact yet")
        self.assertContains(response, 'data-dialog-open="connect-dialog"')
        self.assertContains(response, 'id="connect-dialog"')
        self.assertNotContains(response, 'id="impact-data"')
        self.assertNotContains(response, "data-impact-root")
        self.assertNotContains(response, "data-impact-form")

    def test_chat_ready_state_renders_history_transcripts_citations_and_composer(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "billing-service", "section": "chat"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertContains(response, 'id="chat-data"')
        self.assertContains(response, "data-chat>")
        self.assertContains(response, 'data-chat-session="chat-invoice-total"')
        self.assertContains(response, 'data-chat-transcript="chat-invoice-total">')
        self.assertContains(response, 'data-chat-transcript="chat-billing-imports" hidden>')
        self.assertContains(response, 'data-chat-transcript="chat-refunds" hidden>')
        self.assertContains(response, "<strong>3</strong> conversations")
        self.assertNotContains(response, "sample conversation")
        self.assertContains(response, 'data-chat-example="How is an invoice total calculated?"')
        self.assertContains(response, 'data-chat-example="What would break if calculate_total() changed?"')
        self.assertContains(response, 'data-cite-source="billing/invoice.py:35-41"')
        self.assertContains(response, "data-cite-claim=")
        self.assertContains(response, "Insufficient evidence")
        self.assertContains(response, 'data-chat-current-meta')
        self.assertContains(response, "4 messages · updated Today, 09:18 · Revision 3")
        self.assertContains(response, "data-chat-history-toggle")
        self.assertContains(response, "data-chat-new")
        self.assertContains(response, "data-chat-form")
        self.assertContains(response, 'id="source-drawer"')
        self.assertContains(response, 'id="chat-history-panel"')
        payload = response.context["chat"]["payload"]
        self.assertEqual(len(payload["sessions"]), 3)
        self.assertEqual(payload["defaultSessionId"], payload["sessions"][0]["id"])
        self.assertTrue(payload["scripted"])
        self.assertTrue(payload["sources"])
        self.assertEqual(payload["insufficient"]["citations"], [])
        self.assertEqual(html.count('data-chat-transcript="'), 3)

    def test_chat_processing_state_is_labelled_as_a_revision_one_subset(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "mobile-gateway", "section": "chat"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revision 1 is live while Revision 2 builds")
        self.assertContains(
            response,
            "Revision 1 snapshot: answers cite 8 of 44 files. Revision 2 is building (64%).",
        )
        self.assertContains(response, "<strong>2</strong> conversations")
        self.assertNotContains(response, "Curated sample")
        self.assertNotContains(response, "sample conversation")
        self.assertContains(response, 'data-chat-session="chat-session-revoke"')
        self.assertContains(response, 'data-chat-transcript="chat-offline" hidden>')
        self.assertNotContains(response, "chat-invoice-total")
        self.assertNotContains(response, 'data-dialog-open="connect-dialog"')

    def test_chat_draft_state_shows_onboarding_and_static_examples_without_payload(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "design-notes", "section": "chat"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No repository to ask yet")
        self.assertContains(response, "How is &lt;behaviour&gt; implemented?")
        self.assertContains(response, "pv-chat-examples--draft")
        self.assertContains(response, 'data-dialog-open="connect-dialog"')
        self.assertContains(response, 'id="connect-dialog"')
        self.assertNotContains(response, 'id="chat-data"')
        self.assertNotContains(response, "data-chat>")
        self.assertNotContains(response, 'data-chat-form')
        self.assertNotContains(response, 'id="source-drawer"')

    def test_memory_ready_state_renders_filterable_cards_and_dialogs(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "billing-service", "section": "memory"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertContains(response, 'id="memory-data"')
        self.assertContains(response, "data-memory-root")
        self.assertEqual(html.count('data-memory-card="'), 5)
        self.assertContains(response, 'data-memory-card="mem-round-once"')
        self.assertContains(response, 'data-memory-card="mem-vendor-parser"')
        self.assertContains(response, "pv-memory-card is-archived")
        self.assertContains(response, "Showing 4 of 5 entries")
        self.assertContains(response, "<strong>4</strong> active")
        self.assertContains(response, "<strong>1</strong> archived")
        self.assertContains(response, 'data-memory-status="archived"')
        self.assertContains(response, 'data-memory-tag="billing"')
        self.assertContains(response, 'data-memory-tag-link="billing"')
        self.assertContains(response, "Round invoice totals once with Decimal")
        self.assertContains(response, "Priya Nair")
        self.assertContains(response, "#billing")
        self.assertContains(response, 'id="memory-detail-drawer"')
        self.assertContains(response, 'id="memory-form-dialog"')
        self.assertContains(response, "data-memory-form")
        self.assertContains(response, 'data-memory-field="title"')
        self.assertContains(response, 'data-dialog-open="memory-form-dialog"')
        self.assertNotContains(response, 'data-dialog-open="connect-dialog"')
        payload = response.context["memory"]["payload"]
        self.assertEqual(payload["counts"], {"active": 4, "archived": 1, "all": 5})
        self.assertEqual(len(payload["entries"]), 5)

    def test_memory_processing_state_keeps_its_own_counts_and_live_notice(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "mobile-gateway", "section": "memory"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revision 1 is live while Revision 2 builds")
        self.assertContains(response, "Memory entries belong to the project and stay available across snapshots.")
        self.assertContains(response, "Showing 2 of 3 entries")
        self.assertContains(response, "<strong>2</strong> active")
        self.assertContains(response, "<strong>1</strong> archived")
        self.assertContains(response, 'data-memory-card="mem-mobile-session-store"')
        self.assertContains(response, 'data-memory-card="mem-mobile-rest-sessions"')
        self.assertContains(response, 'data-memory-tag="sessions"')
        self.assertNotContains(response, "mem-round-once")
        self.assertNotContains(response, "Curated sample.")

    def test_memory_draft_state_shows_onboarding_and_record_dialog_without_payload(self):
        url = reverse(
            "demo:screen",
            kwargs={"sample_id": "design-notes", "section": "memory"},
        )
        with self.assertNumQueries(0):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No decisions recorded yet")
        self.assertContains(response, "How agents use memory")
        self.assertContains(response, "Labelled organisational source")
        self.assertContains(response, 'data-dialog-open="connect-dialog"')
        self.assertContains(response, 'id="connect-dialog"')
        self.assertContains(response, 'data-dialog-open="memory-form-dialog"')
        self.assertContains(response, 'id="memory-form-dialog"')
        self.assertContains(response, "data-memory-form")
        self.assertContains(response, 'data-memory-field="title"')
        self.assertNotContains(response, 'id="memory-data"')
        self.assertNotContains(response, "data-memory-root")
        self.assertNotContains(response, 'id="memory-detail-drawer"')

    def test_preview_loads_for_signed_in_users_without_live_workspace_data(self):
        user = get_user_model().objects.create_user(
            username="preview-reviewer", password="preview-pass-123"
        )
        self.client.force_login(user)
        for section in SECTION_ORDER:
            url = reverse(
                "demo:screen",
                kwargs={"sample_id": "billing-service", "section": section},
            )
            with self.subTest(section=section):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context["workspace_projects"], [])
                self.assertNotContains(response, "Sample data")
                self.assertContains(response, "Workspace owner")

        add_response = self.client.get(reverse("demo:add-project"))
        self.assertEqual(add_response.status_code, 200)
        self.assertEqual(add_response.context["workspace_projects"], [])
        self.assertNotContains(add_response, "Sample data")
        self.assertContains(add_response, "New project")

    def test_screen_links_to_previous_and_next_modules(self):
        response = self.client.get(
            reverse(
                "demo:screen",
                kwargs={"sample_id": "billing-service", "section": "twin"},
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            reverse(
                "demo:screen",
                kwargs={"sample_id": "billing-service", "section": "explorer"},
            ),
        )
        self.assertContains(
            response,
            reverse(
                "demo:screen",
                kwargs={"sample_id": "billing-service", "section": "architecture"},
            ),
        )

    def test_styleguide_lists_components_and_icons(self):
        response = self.client.get(reverse("demo:styleguide"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Design system")
        self.assertContains(response, "18 components")
        self.assertNotContains(response, "Sample data")
        self.assertNotContains(response, "UI preview")
        for name in ICON_NAMES:
            self.assertContains(response, f"#i-{name}")

    def test_demo_pages_hide_preview_and_sample_awareness_copy(self):
        urls = [
            reverse("demo:projects"),
            reverse("demo:add-project"),
            reverse("demo:styleguide"),
        ]
        for project in SAMPLE_PROJECTS:
            for section in SECTION_ORDER:
                urls.append(
                    reverse(
                        "demo:screen",
                        kwargs={"sample_id": project["id"], "section": section},
                    )
                )
        forbidden = (
            "Sample data",
            "Preview mode",
            "UI preview",
            "Preview only",
            "Curated sample",
            "Sample projects",
            "Sample account",
            "Sample walkthrough",
            "Preview-only walkthrough",
            "Sample result",
            "Sample excerpt",
            "Sample answer",
            "sample report",
            "sample conversation",
            "scripted answers",
            "Demo Reviewer",
            "Nothing was saved",
            "Nothing was uploaded",
            "never executed in this preview",
        )
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                for phrase in forbidden:
                    self.assertNotContains(response, phrase)

    def test_unknown_project_or_section_returns_404(self):
        missing_section = self.client.get(
            reverse(
                "demo:screen",
                kwargs={"sample_id": "billing-service", "section": "not-a-screen"},
            )
        )
        self.assertEqual(missing_section.status_code, 404)

        missing_project = self.client.get(
            reverse(
                "demo:screen",
                kwargs={"sample_id": "does-not-exist", "section": "overview"},
            )
        )
        self.assertEqual(missing_project.status_code, 404)

    def test_preview_only_accepts_safe_methods(self):
        urls = [
            reverse("demo:projects"),
            reverse("demo:add-project"),
            reverse("demo:styleguide"),
            reverse(
                "demo:screen",
                kwargs={"sample_id": "billing-service", "section": "overview"},
            ),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url).status_code, 405)

    @override_settings(DEMO_UI_ENABLED=False)
    def test_preview_returns_404_when_disabled(self):
        self.assertEqual(self.client.get(reverse("demo:projects")).status_code, 404)
        self.assertEqual(self.client.get(reverse("demo:add-project")).status_code, 404)
        self.assertEqual(self.client.get(reverse("demo:styleguide")).status_code, 404)
        self.assertEqual(
            self.client.get(
                reverse(
                    "demo:screen",
                    kwargs={"sample_id": "billing-service", "section": "overview"},
                )
            ).status_code,
            404,
        )

    def test_shell_and_design_system_assets_exist(self):
        for asset in [
            "css/ds.css",
            "css/preview.css",
            "js/demo.js",
            "icons/sprite.svg",
            "favicon.svg",
        ]:
            with self.subTest(asset=asset):
                self.assertIsNotNone(finders.find(asset))
