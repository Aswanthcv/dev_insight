"""Celery application for DevInsight.

Development uses ``CELERY_TASK_ALWAYS_EAGER=True`` (the explicitly configured
synchronous mode); production points ``CELERY_BROKER_URL`` at Redis.
"""
from __future__ import annotations

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("devinsight")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
