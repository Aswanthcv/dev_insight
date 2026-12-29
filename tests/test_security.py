"""Security controls: CSRF, escaping, secret-file skipping, rate limits."""
from __future__ import annotations

from pathlib import Path

from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.digital_twin.models import SourceFile
from apps.intelligence.orchestration import run_agent

from .helpers import build_zip, create_project, make_user, zip_upload


class CsrfTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("csrf-user")
        cls.project, cls.job = create_project(cls.user)

    def test_csrf_cookie_is_readable_by_javascript(self):
        """AJAX flows (chat, explain) read the cookie for X-CSRFToken.

        ``CSRF_COOKIE_HTTPONLY=True`` silently breaks every scripted POST with
        a 403 — a browser-only failure the Django test client cannot see.
        """
        from django.conf import settings

        self.assertFalse(settings.CSRF_COOKIE_HTTPONLY)
        self.assertIn("X-CSRFToken", Path(
            settings.BASE_DIR, "static", "js", "live.js"
        ).read_text(encoding="utf-8"))
        self.assertIn(
            "X-CSRFToken",
            Path(settings.BASE_DIR, "static", "js", "chat.js").read_text(
                encoding="utf-8"
            ),
        )

    def setUp(self):
        # enforce_csrf_checks mirrors a real browser session.
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)

    def test_memory_create_requires_csrf_token(self):
        response = self.client.post(
            reverse("memory:create", args=[self.project.pk]),
            {
                "title": "A valid title",
                "decision": "A valid decision body",
                "rationale": "",
                "alternatives": "",
                "tags": "",
            },
        )
        self.assertEqual(response.status_code, 403)

    def test_memory_create_succeeds_with_token(self):
        response = self.client.get(reverse("memory:create", args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        token = self.client.cookies["csrftoken"].value
        response = self.client.post(
            reverse("memory:create", args=[self.project.pk]),
            {
                "title": "A valid title",
                "decision": "A valid decision body",
                "rationale": "",
                "alternatives": "",
                "tags": "",
                "csrfmiddlewaretoken": token,
            },
        )
        self.assertEqual(response.status_code, 302)

    def test_reindex_requires_csrf_token(self):
        response = self.client.post(
            reverse("projects:reindex", args=[self.project.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_anonymous_post_is_redirected_to_login(self):
        anon = Client()
        response = anon.post(reverse("projects:reindex", args=[self.project.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])


class OutputEscapingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("escape-user")
        cls.project, cls.job = create_project(cls.user)

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def test_memory_output_is_html_escaped(self):
        payload = {
            "title": "<script>alert('xss')</script>",
            "decision": "<img src=x onerror=alert(1)> is the chosen approach",
            "rationale": "",
            "alternatives": "",
            "tags": "",
        }
        response = self.client.post(
            reverse("memory:create", args=[self.project.pk]), payload
        )
        self.assertEqual(response.status_code, 302)

        listing = self.client.get(reverse("memory:list", args=[self.project.pk]))
        body = listing.content.decode()
        self.assertNotIn("<script>alert('xss')</script>", body)
        self.assertIn("&lt;script&gt;", body)
        self.assertNotIn("<img src=x onerror=alert(1)>", body)

    def test_project_name_is_escaped_in_sidebar(self):
        create_project(self.user, name="<b>bold-name</b>")
        response = self.client.get(reverse("projects:list"))
        body = response.content.decode()
        self.assertNotIn("<b>bold-name</b>", body)
        self.assertIn("&lt;b&gt;bold-name&lt;/b&gt;", body)


class SecretFileTests(TestCase):
    """Secret material must never be indexed or exposed through the twin."""

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("secret-user")
        entries = {
            "app/main.py": b"def run():\n    return 1\n",
            ".env": b"API_KEY=super-secret-value\n",
            ".env.production": b"TOKEN=another-secret\n",
            "certs/server.pem": b"-----BEGIN PRIVATE KEY-----\nnope\n",
            "secrets.yaml": b"password: hunter2\n",
        }
        from apps.projects.services import project_service

        cls.project, cls.job = project_service.create_project(
            cls.user,
            {
                "name": "secret-service",
                "source_type": "zip",
                "archive": zip_upload("secrets.zip", build_zip(entries)),
            },
        )
        from apps.ingestion.services.pipeline import run_ingestion_job

        run_ingestion_job(str(cls.job.pk))
        cls.project.refresh_from_db()

    def test_secret_files_are_not_indexed(self):
        paths = set(
            SourceFile.objects.filter(
                snapshot=self.project.active_snapshot
            ).values_list("relative_path", flat=True)
        )
        self.assertIn("app/main.py", paths)
        for secret in (".env", ".env.production", "certs/server.pem",
                       "secrets.yaml"):
            with self.subTest(secret=secret):
                self.assertNotIn(secret, paths)

    def test_secret_file_limitation_is_disclosed(self):
        snapshot = self.project.active_snapshot
        blob = " ".join(snapshot.limitations)
        self.assertIn("secret", blob)

    def test_secret_content_is_not_retrievable(self):
        self.client = Client()
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("digital_twin:api-file", args=[self.project.pk]),
            {"path": ".env"},
        )
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("super-secret-value", response.content.decode())


class RateLimitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user("rate-user")
        cls.project, cls.job = create_project(cls.user)

    def setUp(self):
        cache.clear()

    @override_settings(AI_RATE_LIMIT_PER_MINUTE=1)
    def test_second_agent_call_is_rate_limited(self):
        first = run_agent(
            "documentation", self.user, self.project,
            self.project.active_snapshot, {"scope": "project", "target": ""},
        )
        self.assertIn(first.status, ("ok", "insufficient_evidence"))

        second = run_agent(
            "documentation", self.user, self.project,
            self.project.active_snapshot, {"scope": "project", "target": ""},
        )
        self.assertEqual(second.status, "error")
        self.assertIn("Rate limit", second.summary)

    @override_settings(AI_RATE_LIMIT_PER_MINUTE=0)
    def test_zero_limit_means_disabled(self):
        for _ in range(3):
            result = run_agent(
                "documentation", self.user, self.project,
                self.project.active_snapshot,
                {"scope": "project", "target": ""},
            )
            self.assertIn(result.status, ("ok", "insufficient_evidence"))


class ErrorPageTests(TestCase):
    def test_unknown_url_renders_404_page(self):
        response = Client().get("/definitely/not/a/real/path/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "not found", status_code=404)

    def test_csrf_failure_renders_403(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(make_user("csrf-403"))
        response = client.post(reverse("accounts:login"), {})
        self.assertEqual(response.status_code, 403)


class AuthFlowTests(TestCase):
    def test_register_login_logout(self):
        client = Client()
        response = client.post(
            reverse("accounts:register"),
            {
                "username": "newcomer",
                "email": "newcomer@example.com",
                "password1": "a-strong-passw0rd!",
                "password2": "a-strong-passw0rd!",
            },
        )
        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            Client().login(username="newcomer", password="a-strong-passw0rd!")
        )

        client = Client()
        client.login(username="newcomer", password="a-strong-passw0rd!")
        response = client.post(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 302)

    def test_login_page_renders(self):
        response = Client().get(reverse("accounts:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sign in")


class ProductionSettingsTests(TestCase):
    """Production guards and static serving are verified in a clean process."""

    def _import_settings(self, secret):
        import os
        import subprocess
        import sys

        from django.conf import settings as django_settings

        env = os.environ.copy()
        env["DJANGO_DEBUG"] = "False"
        env["DJANGO_SECRET_KEY"] = secret
        env["DJANGO_ALLOWED_HOSTS"] = "localhost"
        env.pop("DJANGO_SETTINGS_MODULE", None)
        return subprocess.run(
            [
                sys.executable,
                "-c",
                "import config.settings as s; "
                "print(s.DEBUG); "
                "print('whitenoise.middleware.WhiteNoiseMiddleware' in s.MIDDLEWARE)",
            ],
            cwd=str(django_settings.BASE_DIR),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_production_rejects_placeholder_secret(self):
        result = self._import_settings("change-me-to-a-random-secret-key")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY must be a unique random value", result.stderr)

    def test_production_accepts_random_secret_with_static_middleware(self):
        result = self._import_settings("x" * 48)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertEqual(lines[-2:], ["False", "True"])
