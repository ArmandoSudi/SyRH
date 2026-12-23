from rest_framework.routers import SimpleRouter

from .tarifs_views import GrilleViewSet, TarifViewSet
from .views import ConventionViewSet, PrestataireViewSet

router = SimpleRouter()
router.register("prestataires", PrestataireViewSet, basename="social-prestataire")
router.register("conventions", ConventionViewSet, basename="social-convention")
router.register("grilles", GrilleViewSet, basename="social-grille")
router.register("tarifs", TarifViewSet, basename="social-tarif")

urlpatterns = router.urls
