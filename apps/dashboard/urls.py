"""Dashboard URLs (namespace: dashboard)."""
from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("<uuid:project_id>/overview/", views.overview, name="overview"),
]
