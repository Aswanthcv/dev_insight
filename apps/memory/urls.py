"""Memory URLs (namespace: memory)."""
from django.urls import path

from . import views

app_name = "memory"

urlpatterns = [
    path("<uuid:project_id>/memory/", views.memory_list, name="list"),
    path("<uuid:project_id>/memory/new/", views.memory_create, name="create"),
    path(
        "<uuid:project_id>/memory/<uuid:entry_id>/",
        views.memory_detail,
        name="detail",
    ),
    path(
        "<uuid:project_id>/memory/<uuid:entry_id>/edit/",
        views.memory_edit,
        name="edit",
    ),
    path(
        "<uuid:project_id>/memory/<uuid:entry_id>/archive/",
        views.memory_archive,
        name="archive",
    ),
]
