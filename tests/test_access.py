"""Cross-account isolation: everything returns 404, never 403 or data."""
from __future__ import annotations

from django.test import Client, TestCase
from django.urls import reverse

from apps.digital_twin.models import SourceFile, Symbol

from .helpers import create_project, make_user

PROJECT_PAGES = [
    "dashboard:overview",
    "digital_twin:explorer",
    "digital_twin:twin",
    "digital_twin:architecture",
    "intelligence:documentation",
    "intelligence:impact",
    "intelligence:chat",
    "memory:list",
    "memory:create",
    "projects:settings",
]

PROJECT_APIS = [
    "digital_twin:api-tree",
    "digital_twin:api-file",
    "digital_twin:api-graph",
    "digital_twin:api-node",
    "digital_twin:api-search",
]


class IsolationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("owner")
        cls.intruder = make_user("intruder")
        cls.project, cls.job = create_project(cls.owner)

    def setUp(self):
        self.client = Client()

    def _as_intruder(self):
        self.client.force_login(self.intruder)

    def test_intruder_get_404_on_every_project_page(self):
        self._as_intruder()
        for name in PROJECT_PAGES:
            with self.subTest(page=name):
                response = self.client.get(reverse(name, args=[self.project.pk]))
                self.assertEqual(response.status_code, 404)
                self.assertNotEqual(response.status_code, 403)

    def test_intruder_cannot_post_to_project_actions(self):
        self._as_intruder()
        for name in ("projects:reindex", "projects:delete", "projects:job-retry"):
            with self.subTest(action=name):
                args = [self.project.pk]
                if name == "projects:job-retry":
                    args.append(self.job.pk)
                response = self.client.post(reverse(name, args=args))
                self.assertEqual(response.status_code, 404)

    def test_intruder_json_api_returns_404(self):
        self._as_intruder()
        for name in PROJECT_APIS:
            with self.subTest(api=name):
                response = self.client.get(reverse(name, args=[self.project.pk]))
                self.assertEqual(response.status_code, 404)

    def test_intruder_cannot_read_file_content(self):
        self._as_intruder()
        response = self.client.get(
            reverse("digital_twin:api-file", args=[self.project.pk]),
            {"path": "billing/invoice.py"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("class Invoice", response.content.decode())

    def test_owner_can_read_file_content(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("digital_twin:api-file", args=[self.project.pk]),
            {"path": "billing/invoice.py"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("class Invoice", payload["content"])
        self.assertEqual(payload["language"], "python")

    def test_owner_sees_own_data_intruder_sees_none(self):
        self.client.force_login(self.owner)
        own = self.client.get(reverse("projects:list"))
        self.assertContains(own, "billing-service")

        self._as_intruder()
        other = self.client.get(reverse("projects:list"))
        self.assertNotContains(other, "billing-service")

    def test_intruder_cannot_download_document(self):
        self.client.force_login(self.owner)
        from apps.intelligence.orchestration import run_agent

        run_agent(
            "documentation", self.owner, self.project,
            self.project.active_snapshot, {"scope": "project", "target": ""},
        )
        from apps.intelligence.models import GeneratedDocument

        doc = GeneratedDocument.objects.filter(
            snapshot=self.project.active_snapshot
        ).first()
        self.assertIsNotNone(doc)

        self._as_intruder()
        response = self.client.get(
            reverse("intelligence:documentation-download",
                    args=[self.project.pk, doc.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_search_results_are_snapshot_scoped(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("digital_twin:api-search", args=[self.project.pk]),
            {"q": "invoice"},
        )
        payload = response.json()
        self.assertTrue(payload["results"])
        # Every result must belong to this snapshot's files.
        paths = {
            sf.relative_path
            for sf in SourceFile.objects.filter(
                snapshot=self.project.active_snapshot
            )
        }
        symbols = {
            s.qualified_name
            for s in Symbol.objects.filter(snapshot=self.project.active_snapshot)
        }
        for item in payload["results"]:
            if item["kind"] == "file":
                self.assertIn(item["key"], paths)
            else:
                self.assertIn(item["key"], symbols)
