from rest_framework.routers import SimpleRouter

from .sessions_views import InscriptionViewSet, SessionViewSet
from .views import FormationViewSet, OrganismeViewSet

router = SimpleRouter()
router.register("catalogue", FormationViewSet, basename="formation-catalogue")
router.register("organismes", OrganismeViewSet, basename="formation-organisme")
router.register("sessions", SessionViewSet, basename="formation-session")
router.register("inscriptions", InscriptionViewSet, basename="formation-inscription")

urlpatterns = router.urls
