from rest_framework.routers import SimpleRouter

from .views import OperationViewSet, RegleApprobationViewSet

router = SimpleRouter()
router.register("regles", RegleApprobationViewSet, basename="validations-regle")
router.register("", OperationViewSet, basename="validations-operation")

urlpatterns = router.urls
