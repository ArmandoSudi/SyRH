from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/audit/", include("apps.audit.urls")),
    path("api/referentiels/", include("apps.referentiels.urls")),
    path("api/agents/", include("apps.agents.urls")),
    path("api/validations/", include("apps.validations.urls")),
    path("api/", include("apps.core.urls")),
]
