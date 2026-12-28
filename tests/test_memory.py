"""Organizational memory: create, search, edit, archive and isolation."""
from __future__ import annotations

from django.test import Client, TestCase
from django.urls import reverse

from apps.memory.models import MemoryEntry

from .helpers import create_project, make_user

VALID = {
    "title": "Use PostgreSQL full-text search",
    "decision": "Store decisions as structured memory entries",
    "rationale": "Keyword search alone missed synonymised decisions",
    "alternatives": "Elasticsearch; plain LIKE queries",
    "tags": "storage, search",
}


class MemoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("memory-user")
        cls.project, cls.job = create_project(cls.user)

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def _create(self, **overrides):
        payload = {**VALID, **overrides}
        return self.client.post(
            reverse("memory:create", args=[self.project.pk]), payload
        )

    def test_create_entry_persists_and_redirects(self):
        response = self._create()
        entry = MemoryEntry.objects.get(project=self.project)
        self.assertRedirects(
            response,
            reverse("memory:detail", args=[self.project.pk, entry.pk]),
        )
        self.assertEqual(entry.author, self.user)
        self.assertEqual(entry.status, MemoryEntry.Status.ACTIVE)
        self.assertEqual(entry.tags, "storage, search")

    def test_invalid_entry_rejected(self):
        response = self._create(title="x", decision="y")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(MemoryEntry.objects.count(), 0)
        self.assertContains(response, "at least 3 characters")

    def test_list_shows_only_active_by_default(self):
        self._create(title="Active decision one")
        self._create(title="Active decision two")
        entry = MemoryEntry.objects.first()
        entry.status = MemoryEntry.Status.ARCHIVED
        entry.save(update_fields=["status", "updated_at"])

        response = self.client.get(reverse("memory:list", args=[self.project.pk]))
        self.assertContains(response, "Active decision one")
        self.assertNotContains(response, "Active decision two")

        archived = self.client.get(
            reverse("memory:list", args=[self.project.pk]),
            {"status": "archived"},
        )
        self.assertContains(archived, "Active decision two")
        self.assertNotContains(archived, "Active decision one")

    def test_search_filters_by_title_and_decision(self):
        self._create(title="Prefer service layer")
        self._create(title="Adopt dark mode default")

        response = self.client.get(
            reverse("memory:list", args=[self.project.pk]), {"q": "service"}
        )
        self.assertContains(response, "Prefer service layer")
        self.assertNotContains(response, "Adopt dark mode default")

    def test_tag_filter(self):
        self._create(title="Index with trigram", tags="search")
        self._create(title="Shard by tenant", tags="scale")

        response = self.client.get(
            reverse("memory:list", args=[self.project.pk]), {"tag": "search"}
        )
        self.assertContains(response, "Index with trigram")
        self.assertNotContains(response, "Shard by tenant")

    def test_edit_updates_entry(self):
        self._create()
        entry = MemoryEntry.objects.get(project=self.project)
        response = self.client.post(
            reverse("memory:edit", args=[self.project.pk, entry.pk]),
            {**VALID, "decision": "Revised decision text"},
        )
        entry.refresh_from_db()
        self.assertRedirects(
            response,
            reverse("memory:detail", args=[self.project.pk, entry.pk]),
        )
        self.assertEqual(entry.decision, "Revised decision text")

    def test_archive_toggles_status(self):
        self._create()
        entry = MemoryEntry.objects.get(project=self.project)
        self.client.post(
            reverse("memory:archive", args=[self.project.pk, entry.pk])
        )
        entry.refresh_from_db()
        self.assertEqual(entry.status, MemoryEntry.Status.ARCHIVED)

        self.client.post(
            reverse("memory:archive", args=[self.project.pk, entry.pk])
        )
        entry.refresh_from_db()
        self.assertEqual(entry.status, MemoryEntry.Status.ACTIVE)

    def test_archive_requires_post(self):
        self._create()
        entry = MemoryEntry.objects.get(project=self.project)
        response = self.client.get(
            reverse("memory:archive", args=[self.project.pk, entry.pk])
        )
        self.assertEqual(response.status_code, 405)
        entry.refresh_from_db()
        self.assertEqual(entry.status, MemoryEntry.Status.ACTIVE)

    def test_entries_never_leak_across_projects(self):
        other_user = make_user("memory-other")
        other_project, _ = create_project(other_user, name="other-service")
        self._create(title="Private decision")

        response = self.client.get(
            reverse("memory:list", args=[other_project.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_detail_of_foreign_entry_is_404(self):
        other_user = make_user("memory-other2")
        other_project, _ = create_project(other_user, name="other-two")
        entry = MemoryEntry.objects.create(
            project=other_project,
            author=other_user,
            title="Their decision",
            decision="Not visible to anyone else",
        )
        response = self.client.get(
            reverse("memory:detail", args=[other_project.pk, entry.pk])
        )
        self.assertEqual(response.status_code, 404)
