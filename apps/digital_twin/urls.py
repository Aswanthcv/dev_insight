"""Digital Twin URLs (namespace: digital_twin)."""
from django.urls import path

from . import views

app_name = "digital_twin"

urlpatterns = [
    path("<uuid:project_id>/explorer/", views.explorer, name="explorer"),
    path("<uuid:project_id>/twin/", views.twin, name="twin"),
    path("<uuid:project_id>/architecture/", views.architecture, name="architecture"),
    # JSON endpoints
    path("<uuid:project_id>/api/tree/", views.api_tree, name="api-tree"),
    path("<uuid:project_id>/api/file/", views.api_file, name="api-file"),
    path("<uuid:project_id>/api/graph/", views.api_graph, name="api-graph"),
    path("<uuid:project_id>/api/nodes/", views.api_node, name="api-node"),
    path("<uuid:project_id>/api/search/", views.api_search, name="api-search"),
]
