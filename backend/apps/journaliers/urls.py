from apps.registres.views import routes

from .views import JournalierViewSet

urlpatterns = routes(JournalierViewSet, [
    ("taches/", {"get": "taches"}, "taches"),
])  # fmt: skip
