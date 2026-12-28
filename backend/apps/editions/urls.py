from rest_framework.routers import SimpleRouter

from .views import DocumentViewSet, ModeleViewSet

router = SimpleRouter()
router.register("modeles", ModeleViewSet, basename="modele-document")
router.register("documents", DocumentViewSet, basename="document-edite")

urlpatterns = router.urls
