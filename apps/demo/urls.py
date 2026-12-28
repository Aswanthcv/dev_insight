"""UI preview URLs (namespace: demo).

Mounted at /demo/ only when the preview is enabled in settings. All routes are
GET-only and render sample data.
"""
from django.urls import path

from . import views

app_name = "demo"

urlpatterns = [
    path("", views.projects, name="projects"),
    path("add-project/", views.add_project, name="add-project"),
    path("ui/", views.styleguide, name="styleguide"),
    path("<slug:sample_id>/<slug:section>/", views.screen, name="screen"),
]
