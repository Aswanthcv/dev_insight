"""Root URL configuration for DevInsight."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("demo/", include(("apps.demo.urls", "demo"), namespace="demo")),
    path("accounts/", include(("apps.accounts.urls", "accounts"), namespace="accounts")),
    path("", include(("apps.projects.urls", "projects"), namespace="projects")),
    path("projects/", include(("apps.dashboard.urls", "dashboard"), namespace="dashboard")),
    path("projects/", include(("apps.digital_twin.urls", "digital_twin"), namespace="digital_twin")),
    path("projects/", include(("apps.intelligence.urls", "intelligence"), namespace="intelligence")),
    path("projects/", include(("apps.memory.urls", "memory"), namespace="memory")),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

handler404 = "apps.projects.views.page_not_found"
handler500 = "apps.projects.views.server_error"
