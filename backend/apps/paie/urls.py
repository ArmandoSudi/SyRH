from django.urls import path
from rest_framework.routers import DefaultRouter

from .calcul_views import CalculAgentView, CalculView
from .compte_views import CompteViewSet
from .controle_views import ControleFichierView, ControleView, JustificationView
from .impression_views import BulletinsView, EnTeteViewSet
from .saisie_views import SaisiePaieViewSet
from .views import BaremeViewSet, PeriodePaieViewSet, RubriquePaieViewSet
from .virement_views import (
    OrdreFichierView,
    OrdreView,
    RetourView,
    VirementView,
)

router = DefaultRouter()
router.register("baremes", BaremeViewSet, basename="paie-bareme")
router.register("comptes", CompteViewSet, basename="paie-compte")
router.register("en-tetes", EnTeteViewSet, basename="paie-en-tete")
router.register("periodes", PeriodePaieViewSet, basename="paie-periode")
router.register("rubriques", RubriquePaieViewSet, basename="paie-rubrique")

router.register("elements", SaisiePaieViewSet, basename="paie-element")

urlpatterns = [
    path("calcul/", CalculView.as_view(), name="paie-calcul"),
    path("calcul/<int:pk>/", CalculAgentView.as_view(), name="paie-calcul-agent"),
    path("bulletins/", BulletinsView.as_view(), name="paie-bulletins"),
    path("bulletins/<int:pk>/", BulletinsView.as_view(), name="paie-bulletin"),
    path("controle/", ControleView.as_view(), name="paie-controle"),
    path("controle/justifications/", JustificationView.as_view(), name="paie-justifications"),
    path(
        "controle/justifications/<int:pk>/", JustificationView.as_view(), name="paie-justification"
    ),
    path("controle/<str:format_>/", ControleFichierView.as_view(), name="paie-controle-fichier"),
    path("virements/", VirementView.as_view(), name="paie-virements"),
    path("virements/<int:pk>/", OrdreView.as_view(), name="paie-ordre"),
    path(
        "virements/<int:pk>/fichiers/<int:banque>/",
        OrdreFichierView.as_view(),
        name="paie-ordre-fichier",
    ),
    path("virements/retours/<int:pk>/", RetourView.as_view(), name="paie-retour"),
    *router.urls,
]
