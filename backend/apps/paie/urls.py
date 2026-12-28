from django.urls import path
from rest_framework.routers import DefaultRouter

from .calcul_views import CalculAgentView, CalculView
from .compte_views import CompteViewSet
from .controle_views import ControleFichierView, ControleView, JustificationView
from .decompte_views import (
    AnnulerView,
    DecomptesView,
    EstimationView,
    RetirerDecompteView,
    UnDecompteView,
)
from .double_views import (
    BasculeView,
    ComparaisonView,
    DoubleFichierView,
    DoubleView,
    ExplicationsView,
    ExplicationView,
    ImportView,
    ModeleView,
)
from .envoi_views import EnvoisView
from .etat_views import EtatFichierView, EtatsView, EtatView
from .impression_views import BulletinsView, EnTeteViewSet
from .models import ChangementPret, Pret
from .pret_views import (
    ChangerView,
    CourrierView,
    PretsView,
    RetirerView,
    UnChangementView,
    UnPretView,
)
from .quotes_parts_views import QuotesPartsView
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
    path("periodes/<int:pk>/envois/", EnvoisView.as_view(), name="paie-envois"),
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
    path("decomptes/", DecomptesView.as_view(), name="paie-decomptes"),
    path("decomptes/estimation/", EstimationView.as_view(), name="paie-decompte-estimation"),
    path("decomptes/<int:pk>/", UnDecompteView.as_view(), name="paie-decompte"),
    path(
        "decomptes/<int:pk>/retirer/", RetirerDecompteView.as_view(), name="paie-decompte-retirer"
    ),
    path("decomptes/<int:pk>/annuler/", AnnulerView.as_view(), name="paie-decompte-annuler"),
    path("double/", DoubleView.as_view(), name="paie-double"),
    path("double/bascule/", BasculeView.as_view(), name="paie-double-bascule"),
    path(
        "double/explications/<int:pk>/", ExplicationView.as_view(), name="paie-double-explication"
    ),
    path(
        "double/<str:mois>/explications/",
        ExplicationsView.as_view(),
        name="paie-double-explications",
    ),
    path(
        "double/<str:mois>/fichier/<str:format_>/",
        DoubleFichierView.as_view(),
        name="paie-double-fichier",
    ),
    path("double/<str:mois>/", ComparaisonView.as_view(), name="paie-double-mois"),
    path("double/<str:mois>/modele/", ModeleView.as_view(), name="paie-double-modele"),
    path("double/<str:mois>/import/", ImportView.as_view(), name="paie-double-import"),
    path("etats/", EtatsView.as_view(), name="paie-etats"),
    path("etats/<slug:code>/", EtatView.as_view(), name="paie-etat"),
    path("etats/<slug:code>/<slug:format_>/", EtatFichierView.as_view(), name="paie-etat-fichier"),
    path("prets/", PretsView.as_view(), name="paie-prets"),
    path("prets/<int:pk>/", UnPretView.as_view(), name="paie-pret"),
    path("prets/<int:pk>/courrier/", CourrierView.as_view(), name="paie-pret-courrier"),
    path("prets/<int:pk>/retirer/", RetirerView.as_view(modele=Pret), name="paie-pret-retirer"),
    path("prets/<int:pk>/changements/", ChangerView.as_view(), name="paie-pret-changer"),
    path("prets/changements/<int:pk>/", UnChangementView.as_view(), name="paie-pret-changement"),
    path(
        "prets/changements/<int:pk>/retirer/",
        RetirerView.as_view(modele=ChangementPret),
        name="paie-pret-changement-retirer",
    ),
    path("virements/", VirementView.as_view(), name="paie-virements"),
    path("virements/<int:pk>/", OrdreView.as_view(), name="paie-ordre"),
    path(
        "virements/<int:pk>/fichiers/<int:banque>/",
        OrdreFichierView.as_view(),
        name="paie-ordre-fichier",
    ),
    path("virements/retours/<int:pk>/", RetourView.as_view(), name="paie-retour"),
    path("quotes-parts/", QuotesPartsView.as_view(), name="paie-quotes-parts"),
    *router.urls,
]
