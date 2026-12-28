from django.urls import path
from rest_framework.routers import SimpleRouter

from .plans_views import BesoinViewSet, PlanViewSet
from .sessions_views import EnFormationView, FormationsAgentView, InscriptionViewSet, SessionViewSet
from .statistiques_views import StatistiquesExcelView, StatistiquesView
from .views import FormationViewSet, OrganismeViewSet

router = SimpleRouter()
router.register("catalogue", FormationViewSet, basename="formation-catalogue")
router.register("organismes", OrganismeViewSet, basename="formation-organisme")
router.register("sessions", SessionViewSet, basename="formation-session")
router.register("inscriptions", InscriptionViewSet, basename="formation-inscription")
router.register("plans", PlanViewSet, basename="formation-plan")
router.register("besoins", BesoinViewSet, basename="formation-besoin")

urlpatterns = [
    path("statistiques/", StatistiquesView.as_view(), name="formation-statistiques"),
    path("statistiques/excel/", StatistiquesExcelView.as_view(), name="formation-stats-excel"),
    path("en-cours/", EnFormationView.as_view(), name="formation-en-cours"),
    path("agents/<int:agent_pk>/", FormationsAgentView.as_view(), name="formation-agent"),
    *router.urls,
]
