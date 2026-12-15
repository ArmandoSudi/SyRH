from rest_framework.routers import DefaultRouter

from .views import BaremeViewSet, RubriquePaieViewSet

router = DefaultRouter()
router.register("baremes", BaremeViewSet, basename="paie-bareme")
router.register("rubriques", RubriquePaieViewSet, basename="paie-rubrique")

urlpatterns = router.urls
