from rest_framework.routers import DefaultRouter

from .views import RubriquePaieViewSet

router = DefaultRouter()
router.register("rubriques", RubriquePaieViewSet, basename="paie-rubrique")

urlpatterns = router.urls
