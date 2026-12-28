"""Celery tasks for ingestion.

Development runs with ``CELERY_TASK_ALWAYS_EAGER=True`` (synchronous mode);
in that mode the job is executed in a daemon thread so HTTP requests stay
responsive while real progress is persisted for the UI to poll. Production
uses Redis-backed workers through the normal Celery dispatch path.
"""
from __future__ import annotations

import logging
import threading

from celery import shared_task

logger = logging.getLogger("devinsight.ingestion")


@shared_task(name="ingestion.run_ingestion_job", ignore_result=True)
def run_ingestion_job_task(job_id: str) -> None:
    from .services.pipeline import run_ingestion_job

    run_ingestion_job(job_id)


def enqueue_ingestion(job) -> None:
    """Dispatch an ingestion job (synchronously in eager dev mode)."""
    from django.conf import settings

    job_id = str(job.pk)
    if getattr(settings, "TESTING", False):
        # Tests run against an in-memory SQLite database; a writer thread
        # would contend for the shared cache, so execute inline instead.
        _run_safe(job_id)
    elif settings.CELERY_TASK_ALWAYS_EAGER:
        thread = threading.Thread(
            target=_run_safe, args=(job_id,), daemon=True,
            name=f"ingest-{job_id[:8]}",
        )
        thread.start()
    else:
        run_ingestion_job_task.delay(job_id)


def _run_safe(job_id: str) -> None:
    from .services.pipeline import run_ingestion_job

    try:
        run_ingestion_job(job_id)
    except Exception:  # pragma: no cover - last-resort guard
        logger.exception("Ingestion thread crashed for job %s", job_id)
