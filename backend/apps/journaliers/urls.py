from apps.registres.views import routes

from .views import JournalierViewSet

urlpatterns = routes(JournalierViewSet, [
    ("taches/", {"get": "taches"}, "taches"),
    ("jours/", {"get": "jours", "post": "enregistrer"}, "jours"),
    ("jours/soumettre/", {"post": "soumettre"}, "jours-soumettre"),
    ("jours/export/", {"get": "export"}, "jours-export"),
])  # fmt: skip
