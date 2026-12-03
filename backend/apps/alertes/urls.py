from rest_framework.routers import SimpleRouter

from .views import AlerteViewSet

router = SimpleRouter()
router.register("", AlerteViewSet, basename="alertes-alerte")

urlpatterns = router.urls
