from apps.registres.views import routes

from .views import StagiaireViewSet

ATTESTATION = "<int:pk>/stages/<int:periode_pk>/attestation/"

urlpatterns = routes(StagiaireViewSet, [
    ("etablissements/", {"get": "etablissements"}, "etablissements"),
    ("primes/", {"get": "primes"}, "primes"),
    ("primes/export/", {"get": "primes_export"}, "primes-export"),
    (ATTESTATION, {"post": "attestation"}, "attestation"),
])  # fmt: skip
