"""Project URLs (namespace: projects)."""
from django.urls import path

from . import views

app_name = "projects"

urlpatterns = [
    path("", views.project_list, name="list"),
    path("new/", views.project_new, name="new"),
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
