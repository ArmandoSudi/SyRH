from rest_framework.routers import SimpleRouter

from .views import ListeViewSet

router = SimpleRouter()
router.register("", ListeViewSet, basename="liste")

urlpatterns = router.urls
