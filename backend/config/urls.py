from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/audit/", include("apps.audit.urls")),
    path("api/referentiels/", include("apps.referentiels.urls")),
    path("api/agents/", include("apps.agents.urls")),
    path("api/stagiaires/", include("apps.stagiaires.urls")),
    path("api/journaliers/", include("apps.journaliers.urls")),
    path("api/paie/", include("apps.paie.urls")),
    path("api/social/", include("apps.social.urls")),
    path("api/formation/", include("apps.formation.urls")),
    path("api/editions/", include("apps.editions.urls")),
    path("api/listes/", include("apps.listes.urls")),
    path("api/pilotage/", include("apps.pilotage.urls")),
    path("api/validations/", include("apps.validations.urls")),
    path("api/alertes/", include("apps.alertes.urls")),
    path("api/", include("apps.core.urls")),
]
