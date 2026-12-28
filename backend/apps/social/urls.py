from rest_framework.routers import SimpleRouter

from .bons_views import BonViewSet, TypeSoinViewSet
from .consommation_views import ConsommationViewSet
from .exclusions_views import ExclusionViewSet
from .factures_views import FactureViewSet, LigneFactureViewSet
from .tarifs_views import GrilleViewSet, TarifViewSet
from .views import ConventionViewSet, PrestataireViewSet

router = SimpleRouter()
router.register("prestataires", PrestataireViewSet, basename="social-prestataire")
router.register("conventions", ConventionViewSet, basename="social-convention")
router.register("grilles", GrilleViewSet, basename="social-grille")
router.register("tarifs", TarifViewSet, basename="social-tarif")
router.register("bons", BonViewSet, basename="social-bon")
router.register("types-soin", TypeSoinViewSet, basename="social-type-soin")
router.register("factures", FactureViewSet, basename="social-facture")
router.register("lignes-facture", LigneFactureViewSet, basename="social-ligne-facture")
router.register("consommation", ConsommationViewSet, basename="social-consommation")
router.register("exclusions", ExclusionViewSet, basename="social-exclusion")

urlpatterns = router.urls
