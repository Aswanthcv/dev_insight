"""Retry tracked cleanup failures, including orphaned records for deleted projects."""
from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.projects.models import CleanupRecord
from apps.projects.services.project_service import retry_cleanup_record


class Command(BaseCommand):
    help = "Retry unresolved cleanup records (storage, vectors, database)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--id",
            dest="record_id",
            default="",
            help="Retry a single cleanup record by UUID.",
        )

    def handle(self, *args, **options):
        records = CleanupRecord.objects.filter(resolved=False)
        if options["record_id"]:
            records = records.filter(pk=options["record_id"])
        attempted = 0
        resolved = 0
        for record in records.iterator():
            attempted += 1
            errors = retry_cleanup_record(record)
            if errors:
                self.stderr.write(
                    f"Cleanup {record.pk} ({record.target}) still failed: "
                    + "; ".join(errors)
                )
            else:
                resolved += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Resolved cleanup {record.pk} ({record.target})."
                    )
                )
        self.stdout.write(f"Retried {attempted} record(s); resolved {resolved}.")
