"""Intelligence URLs (namespace: intelligence)."""
from django.urls import path

from . import views

app_name = "intelligence"

urlpatterns = [
    path("<uuid:project_id>/documentation/", views.documentation, name="documentation"),
    path(
        "<uuid:project_id>/documentation/<uuid:doc_id>/download/",
        views.documentation_download,
        name="documentation-download",
    ),
    path("<uuid:project_id>/impact/", views.impact, name="impact"),
    path(
        "<uuid:project_id>/impact/<uuid:report_id>/",
        views.impact_report,
        name="impact_report",
    ),
    path("<uuid:project_id>/chat/", views.chat, name="chat"),
    path("<uuid:project_id>/api/explain/", views.api_explain, name="api-explain"),
]
