"""Project URLs (namespace: projects)."""
from django.urls import path

from . import views

app_name = "projects"

urlpatterns = [
    path("", views.project_list, name="list"),
    path("about/", views.about, name="about"),
    path("new/", views.project_new, name="new"),
    # Spec-compatible aliases (ARCHITECTURE.md routes); canonical reverses stay
    # `/` and `/new/` so existing links and tests keep working.
    path("projects/", views.project_list, name="list-spec"),
    path("projects/new/", views.project_new, name="new-spec"),
    path(
        "projects/<uuid:project_id>/settings/",
        views.project_settings,
        name="settings-spec",
    ),
    path("cleanup/<uuid:record_id>/retry/", views.cleanup_retry, name="cleanup-retry"),
    path("<uuid:project_id>/", views.project_detail_redirect, name="detail"),
    path("<uuid:project_id>/settings/", views.project_settings, name="settings"),
    path("<uuid:project_id>/reindex/", views.project_reindex, name="reindex"),
    path("<uuid:project_id>/delete/", views.project_delete, name="delete"),
    path(
        "<uuid:project_id>/jobs/<uuid:job_id>/",
        views.job_status,
        name="job-status",
    ),
    path(
        "<uuid:project_id>/jobs/<uuid:job_id>/retry/",
        views.job_retry,
        name="job-retry",
    ),
]
