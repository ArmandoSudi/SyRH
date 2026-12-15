from django.urls import path
from rest_framework.routers import DefaultRouter

from .calcul_views import CalculAgentView, CalculView
from .views import BaremeViewSet, PeriodePaieViewSet, RubriquePaieViewSet

router = DefaultRouter()
router.register("baremes", BaremeViewSet, basename="paie-bareme")
router.register("periodes", PeriodePaieViewSet, basename="paie-periode")
router.register("rubriques", RubriquePaieViewSet, basename="paie-rubrique")

urlpatterns = [
    path("calcul/", CalculView.as_view(), name="paie-calcul"),
    path("calcul/<int:pk>/", CalculAgentView.as_view(), name="paie-calcul-agent"),
    *router.urls,
]
