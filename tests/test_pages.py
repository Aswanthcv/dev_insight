"""Every dashboard section renders for the project owner and only for them."""
from __future__ import annotations

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .helpers import create_project, make_user

PAGE_URLS = [
    ("dashboard:overview", []),
    ("digital_twin:explorer", []),
    ("digital_twin:twin", []),
    ("digital_twin:architecture", []),
    ("intelligence:documentation", []),
    ("intelligence:impact", []),
    ("intelligence:chat", []),
    ("memory:list", []),
]


class AboutPageTests(TestCase):
    @override_settings(DEMO_UI_ENABLED=False)
    def test_about_page_is_public_and_describes_devinsight(self):
        with self.assertNumQueries(0):
            response = Client().get(reverse("projects:about"))
        self.assertEqual(response.status_code, 200)
        for text in (
            "About DevInsight",
            "A digital twin for your codebase",
            "From repository to grounded answers",
            "Workspace modules",
            "Privacy, isolation and honest AI",
            "Static analysis only",
            "Optional LLM",
            "Validated citations and explicit gaps",
            'href="/about/" aria-current="page"',
            "css/about.css",
        ):
            with self.subTest(text=text):
                self.assertContains(response, text)
        self.assertNotContains(response, "At a glance")
        self.assertNotContains(response, "pv-hero__panel")
        self.assertContains(response, f'href="{reverse("accounts:login")}"')
        self.assertContains(response, f'href="{reverse("accounts:register")}"')
        self.assertNotContains(response, f'action="{reverse("accounts:logout")}"')
        self.assertNotContains(response, "off by default")
        self.assertNotContains(response, "Explore the sample preview")
        self.assertNotContains(response, reverse("demo:projects"))

    @override_settings(DEMO_UI_ENABLED=True)
    def test_about_page_has_no_sample_preview_links(self):
        response = Client().get(reverse("projects:about"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("demo:projects"))
        self.assertNotContains(response, "Explore the sample preview")
        self.assertNotContains(response, "sample preview")

    def test_auth_pages_link_to_about(self):
        about_url = reverse("projects:about")
        for name in ("accounts:login", "accounts:register"):
            with self.subTest(page=name):
                response = Client().get(reverse(name))
                self.assertContains(response, f'href="{about_url}"')
                self.assertContains(response, "About DevInsight")

    def test_about_page_for_signed_in_user_uses_workspace_links(self):
        user = make_user("about-user")
        client = Client()
        client.force_login(user)
        response = client.get(reverse("projects:about"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Open your projects")
        self.assertContains(response, f'href="{reverse("projects:new")}"')
        self.assertContains(response, f'href="{reverse("projects:list")}"')
        self.assertContains(response, f'action="{reverse("accounts:logout")}"')
        self.assertContains(response, 'href="/about/" aria-current="page"')
        projects = client.get(reverse("projects:list"))
        self.assertContains(projects, f'href="{reverse("projects:about")}"')
        self.assertContains(projects, "About DevInsight")


class PageRenderingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("owner")
        cls.project, cls.job = create_project(cls.owner)

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.owner)

    def test_project_list_renders(self):
        response = self.client.get(reverse("projects:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "billing-service")

    def test_project_new_renders(self):
        response = self.client.get(reverse("projects:new"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "GitHub repository URL")

    def test_project_settings_renders(self):
        response = self.client.get(
            reverse("projects:settings", args=[self.project.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Snapshots")

    def test_all_sections_render(self):
        for name, args in PAGE_URLS:
            with self.subTest(page=name):
                url = reverse(name, args=args or [self.project.pk])
                response = self.client.get(url)
                self.assertEqual(
                    response.status_code, 200,
                    f"{name} returned {response.status_code}",
                )

    def test_overview_shows_real_metrics(self):
        response = self.client.get(
            reverse("dashboard:overview", args=[self.project.pk])
        )
        self.assertContains(response, "Language composition")
        self.assertContains(response, "billing/invoice.py")

    def test_explorer_renders_selected_file(self):
        response = self.client.get(
            reverse("digital_twin:explorer", args=[self.project.pk]),
            {"file": "billing/invoice.py", "line": 10},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "class Invoice")
        self.assertContains(response, 'id="L10"')

    def test_explorer_unknown_file_is_404(self):
        response = self.client.get(
            reverse("digital_twin:explorer", args=[self.project.pk]),
            {"file": "does/not/exist.py"},
        )
        self.assertEqual(response.status_code, 404)

    def test_twin_tabs_render(self):
        for tab in ("files", "symbols", "edges", "dependencies", "commits", "unresolved"):
            with self.subTest(tab=tab):
                response = self.client.get(
                    reverse("digital_twin:twin", args=[self.project.pk]),
                    {"tab": tab},
                )
                self.assertEqual(response.status_code, 200)

    def test_explorer_tree_api_is_scoped(self):
        response = self.client.get(
            reverse("digital_twin:api-tree", args=[self.project.pk])
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["snapshot"], str(self.project.active_snapshot_id))
        names = {child["name"] for child in payload["children"]}
        self.assertIn("billing", names)

    def test_graph_api_returns_nodes_and_edges(self):
        response = self.client.get(
            reverse("digital_twin:api-graph", args=[self.project.pk])
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertGreater(len(payload["nodes"]), 0)
        self.assertGreater(len(payload["edges"]), 0)

    def test_search_api_requires_query(self):
        response = self.client.get(
            reverse("digital_twin:api-search", args=[self.project.pk]), {"q": "x"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"], [])

    def test_login_required_for_every_section(self):
        anon = Client()
        for name, _ in PAGE_URLS:
            with self.subTest(page=name):
                response = anon.get(reverse(name, args=[self.project.pk]))
                self.assertEqual(response.status_code, 302)
                self.assertIn("/accounts/login/", response["Location"])

    def test_project_settings_page_lists_snapshot(self):
        response = self.client.get(
            reverse("projects:settings", args=[self.project.pk])
        )
        self.assertContains(response, "rev1")
        self.assertContains(response, "Re-index")
