from django.urls import path
from rest_framework.routers import DefaultRouter

from .calcul_views import CalculAgentView, CalculView
from .saisie_views import SaisiePaieViewSet
from .views import BaremeViewSet, PeriodePaieViewSet, RubriquePaieViewSet

router = DefaultRouter()
router.register("baremes", BaremeViewSet, basename="paie-bareme")
router.register("periodes", PeriodePaieViewSet, basename="paie-periode")
router.register("rubriques", RubriquePaieViewSet, basename="paie-rubrique")

router.register("elements", SaisiePaieViewSet, basename="paie-element")

urlpatterns = [
    path("calcul/", CalculView.as_view(), name="paie-calcul"),
    path("calcul/<int:pk>/", CalculAgentView.as_view(), name="paie-calcul-agent"),
    *router.urls,
]
