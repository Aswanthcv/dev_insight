"""Create a demo account and ingest the bundled fixture repository.

Usage:
    python manage.py load_demo
    python manage.py load_demo --username alice --password secret-pass-123
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.core.files.uploadedfile import SimpleUploadedFile

FIXTURE_ROOT = Path(settings.BASE_DIR) / "fixtures" / "demo_project"


class Command(BaseCommand):
    help = (
        "Create a demo user and a project ingested from fixtures/demo_project."
    )

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo")
        parser.add_argument("--password", default="demo-passw0rd!")
        parser.add_argument("--project-name", default="billing-service")

    def handle(self, *args, **options):
        if not FIXTURE_ROOT.is_dir():
            raise SystemExit(f"Fixture not found: {FIXTURE_ROOT}")

        User = get_user_model()
        username = options["username"]
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"email": f"{username}@example.com"},
        )
        if created:
            user.set_password(options["password"])
            user.save(update_fields=["password"])
            self.stdout.write(f"Created user '{username}'.")
        else:
            self.stdout.write(f"User '{username}' already exists.")

        if user.projects.filter(name=options["project_name"]).exists():
            self.stdout.write(
                self.style.WARNING(
                    f"Project '{options['project_name']}' already exists — "
                    "nothing to do."
                )
            )
            return

        archive = SimpleUploadedFile(
            "demo_project.zip",
            _zip_fixture(),
            content_type="application/zip",
        )
        from apps.ingestion.services.pipeline import run_ingestion_job
        from apps.projects.services import project_service

        project, job = project_service.create_project(
            user,
            {
                "name": options["project_name"],
                "description": "Bundled demo fixture (fixtures/demo_project)",
                "source_type": "zip",
                "archive": archive,
            },
        )
        run_ingestion_job(str(job.pk))
        project.refresh_from_db()
        job.refresh_from_db()

        self.stdout.write(
            self.style.SUCCESS(
                f"Project '{project.name}' ingested "
                f"(status={project.status}, job={job.status})."
            )
        )
        self.stdout.write(f"  Sign in: /accounts/login/  "
                          f"username='{username}'  "
                          f"password='{options['password']}'")
        self.stdout.write(f"  Overview: /projects/{project.pk}/overview/")


def _zip_fixture() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(FIXTURE_ROOT.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(FIXTURE_ROOT).as_posix())
    return buffer.getvalue()
