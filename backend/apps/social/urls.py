from rest_framework.routers import SimpleRouter

from .views import ConventionViewSet, PrestataireViewSet

router = SimpleRouter()
router.register("prestataires", PrestataireViewSet, basename="social-prestataire")
router.register("conventions", ConventionViewSet, basename="social-convention")

urlpatterns = router.urls
